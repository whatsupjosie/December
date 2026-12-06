//! Continuous camera video for recording: `pubcast.renderer.video.v1`.
//!
//! The studio's existing recorder (`modules/capture.py`) runs one FFmpeg per
//! camera and reads each camera as an input. This module is that input for the
//! Rust cameras: FFmpeg asks
//! `GET /video/<camera_id>?width=W&height=H&fps=F` on 127.0.0.1 and receives raw
//! RGBA pictures (`W * H * 4` bytes each, top row first), one per frame slot,
//! until it hangs up. Nothing is buffered beyond two pictures per camera.
//!
//! Timing. Every feed with the same frame rate shares one clock: slot `n` is
//! `epoch + n / fps`, and all cameras of a slot are drawn from the same moment
//! in one GPU submission, so frame `k` of one camera's file and frame `k` of
//! another's (counted from the same slot) show the same instant.
//!
//! A feed is a constant frame rate stream, so its length always matches the
//! wall clock:
//! * when drawing falls behind (a slow GPU), the slots it could not draw are
//!   filled with the previous picture (`duplicated` in the stats);
//! * when the reader falls behind (an encoder slower than real time), slots it
//!   cannot take are dropped (`dropped`), because filling them would only put
//!   it further behind. FFmpeg's own speed report shows the same thing.
//! * a camera that cannot be drawn (unregistered, no pose) is black (`black`).
//!
//! Access: only from this machine, and only with the video key, which is random
//! for every renderer run and given out on the authenticated control socket.
//! The key travels in a request header, so it is never part of an address that
//! FFmpeg writes into a recording's log.

use std::collections::{HashMap, HashSet};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use serde_json::json;
use sha2::{Digest, Sha256};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::sync::{broadcast, mpsc};
use tokio::time::{self, MissedTickBehavior};
use tracing::{info, warn};

use crate::camera_control::CameraFleet;
use crate::native_frame::{VideoJob, VideoScene, VIDEO_MAX_HEIGHT, VIDEO_MAX_WIDTH, VIDEO_MIN_SIDE};
use crate::{AvatarRegistry, Painter, MOCAP_FRESH};

pub const VIDEO_PROTOCOL: &str = "pubcast.renderer.video.v1";
pub const MAX_VIDEO_FPS: u32 = 120;
pub const KEY_HEADER: &str = "x-pubcast-video-key";
const MAX_FEEDS: usize = 16;
/// Pictures waiting for one reader; more than this and slots are dropped for it.
const FEED_DEPTH: usize = 2;
const REQUEST_LIMIT: usize = 8 * 1024;

#[derive(Debug, Default, Clone, Serialize)]
pub struct FeedStats {
    pub feed: u64,
    pub camera_id: String,
    pub width: u32,
    pub height: u32,
    pub fps: u32,
    /// The clock slot of the feed's first picture: line two files up by it.
    pub first_slot: Option<u64>,
    pub first_slot_unix: Option<f64>,
    pub started_unix: f64,
    pub ended_unix: Option<f64>,
    /// Pictures written to the reader, duplicates and black included.
    pub written: u64,
    pub drawn: u64,
    pub duplicated: u64,
    pub dropped: u64,
    pub black: u64,
    pub last_gap: Option<String>,
    pub ended_because: Option<String>,
}

struct Delivery {
    picture: Arc<Vec<u8>>,
    /// Copies of the previous picture to write first: slots the clock could not draw.
    fill: u64,
}

struct Feed {
    id: u64,
    camera_id: String,
    width: u32,
    height: u32,
    fps: u32,
    tx: mpsc::Sender<Delivery>,
    state: Mutex<FeedState>,
}

#[derive(Default)]
struct FeedState {
    last_slot: Option<u64>,
    pending_fill: u64,
    stats: FeedStats,
}

impl Feed {
    fn offer(&self, slot: u64, slot_unix: f64, picture: Arc<Vec<u8>>, gap: Option<&str>) {
        let mut state = self.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        let skipped = state.last_slot.map(|last| slot.saturating_sub(last + 1)).unwrap_or(0);
        state.last_slot = Some(slot);
        if state.stats.first_slot.is_none() {
            state.stats.first_slot = Some(slot);
            state.stats.first_slot_unix = Some(slot_unix);
        }
        state.pending_fill += skipped;
        let fill = state.pending_fill;
        match self.tx.try_send(Delivery { picture, fill }) {
            Ok(()) => {
                state.pending_fill = 0;
                state.stats.duplicated += fill;
                state.stats.written += fill + 1;
                match gap {
                    None => state.stats.drawn += 1,
                    Some(reason) => {
                        state.stats.black += 1;
                        if state.stats.last_gap.as_deref() != Some(reason) {
                            state.stats.last_gap = Some(reason.to_string());
                        }
                    }
                }
            }
            Err(mpsc::error::TrySendError::Full(_)) => {
                // The reader is behind. This slot's picture is not delivered, but the slot is kept:
                // the next picture that goes out is preceded by a repeat for it, so the file's
                // length still matches the clock and cameras stay in step with each other.
                state.stats.dropped += 1;
                state.pending_fill += 1;
            }
            Err(mpsc::error::TrySendError::Closed(_)) => {}
        }
    }

    fn stats(&self) -> FeedStats {
        self.state.lock().unwrap_or_else(|poisoned| poisoned.into_inner()).stats.clone()
    }
}

struct Board {
    feeds: Vec<Arc<Feed>>,
    clocks: HashSet<u32>,
    /// Finished feeds, newest last, so a recorder can read a feed's account after it hangs up.
    finished: Vec<FeedStats>,
}

#[derive(Clone)]
pub struct VideoHub {
    inner: Arc<HubInner>,
}

struct HubInner {
    key: String,
    port: Mutex<Option<u16>>,
    epoch: Instant,
    epoch_unix: f64,
    next_id: AtomicU64,
    board: Mutex<Board>,
    painter: Painter,
    registry: AvatarRegistry,
    fleet: CameraFleet,
}

#[derive(Debug, Deserialize)]
struct VideoRequest {
    protocol: String,
    #[serde(default)]
    token: String,
    request_id: String,
    action: String,
}

impl VideoHub {
    pub fn new(painter: Painter, registry: AvatarRegistry, fleet: CameraFleet) -> Self {
        Self { inner: Arc::new(HubInner {
            key: random_key(),
            port: Mutex::new(None),
            epoch: Instant::now(),
            epoch_unix: unix_now(),
            next_id: AtomicU64::new(1),
            board: Mutex::new(Board { feeds: Vec::new(), clocks: HashSet::new(), finished: Vec::new() }),
            painter,
            registry,
            fleet,
        }) }
    }

    pub fn looks_like(text: &str) -> bool {
        text.contains("\"protocol\"") && text.contains(VIDEO_PROTOCOL)
    }

    fn board(&self) -> std::sync::MutexGuard<'_, Board> {
        self.inner.board.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    /// The control-socket request: `key` (where and how to read video) or `feeds` (what each feed did).
    pub fn handle(&self, text: &str) -> String {
        let reply = |request_id: &str, error: Option<&str>, extra: serde_json::Value| {
            let mut message = json!({ "protocol": VIDEO_PROTOCOL, "type": "ack", "request_id": request_id,
                                      "ok": error.is_none(), "error": error });
            if let (Some(target), Some(fields)) = (message.as_object_mut(), extra.as_object()) {
                for (name, value) in fields {
                    target.insert(name.clone(), value.clone());
                }
            }
            message.to_string()
        };
        let request: VideoRequest = match serde_json::from_str(text) {
            Ok(request) => request,
            Err(error) => return reply("", Some(&error.to_string()), json!({})),
        };
        let id = request.request_id.as_str();
        if request.protocol != VIDEO_PROTOCOL {
            return reply(id, Some("unsupported protocol"), json!({}));
        }
        if !self.inner.fleet.authorized(&request.token) {
            return reply(id, Some("unauthorized"), json!({}));
        }
        match request.action.as_str() {
            "key" => match *self.inner.port.lock().unwrap_or_else(|p| p.into_inner()) {
                None => reply(id, Some("the video port is not open"), json!({})),
                Some(port) => reply(id, None, json!({
                    "key": self.inner.key, "host": "127.0.0.1", "port": port, "header": KEY_HEADER,
                    "pixel_format": "rgba", "max_fps": MAX_VIDEO_FPS, "max_width": VIDEO_MAX_WIDTH,
                    "max_height": VIDEO_MAX_HEIGHT, "epoch_unix": self.inner.epoch_unix,
                })),
            },
            "feeds" => reply(id, None, json!({ "feeds": self.feeds_report() })),
            _ => reply(id, Some("unsupported action"), json!({})),
        }
    }

    fn feeds_report(&self) -> serde_json::Value {
        let board = self.board();
        let live: Vec<FeedStats> = board.feeds.iter().map(|feed| feed.stats()).collect();
        json!({ "live": live, "finished": board.finished })
    }

    /// Listen for video readers on 127.0.0.1 only. Never returns while the port is open.
    pub async fn serve(self, port: u16, mut shutdown: broadcast::Receiver<()>) {
        let listener = match TcpListener::bind(("127.0.0.1", port)).await {
            Ok(listener) => listener,
            Err(error) => {
                warn!("Camera video port 127.0.0.1:{port} could not open: {error}; Rust cameras cannot be recorded");
                return;
            }
        };
        *self.inner.port.lock().unwrap_or_else(|p| p.into_inner()) = Some(port);
        info!("Camera video for recording on 127.0.0.1:{port}");
        loop {
            tokio::select! {
                accepted = listener.accept() => match accepted {
                    Ok((stream, _)) => {
                        let hub = self.clone();
                        let stop = shutdown.resubscribe();
                        tokio::spawn(async move { hub.reader(stream, stop).await; });
                    }
                    Err(error) => warn!("Camera video accept failed: {error}"),
                },
                _ = shutdown.recv() => break,
            }
        }
    }

    async fn reader(&self, mut stream: TcpStream, shutdown: broadcast::Receiver<()>) {
        let _ = stream.set_nodelay(true);
        let request = match time::timeout(Duration::from_secs(5), read_request(&mut stream)).await {
            Ok(Ok(request)) => request,
            Ok(Err(error)) => return respond(&mut stream, 400, &error).await,
            Err(_) => return respond(&mut stream, 408, "the request did not arrive").await,
        };
        if request.method != "GET" {
            return respond(&mut stream, 405, "only GET is served").await;
        }
        let presented = request.headers.get(KEY_HEADER).map(String::as_str).unwrap_or("");
        if !same_secret(presented, &self.inner.key) {
            return respond(&mut stream, 403, "the video key is missing or wrong").await;
        }
        if request.path == "/video/feeds" {
            let body = self.feeds_report().to_string();
            let head = format!("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\
                                Cache-Control: no-store\r\nConnection: close\r\n\r\n", body.len());
            let _ = stream.write_all(head.as_bytes()).await;
            let _ = stream.write_all(body.as_bytes()).await;
            return;
        }
        let Some(camera_id) = request.path.strip_prefix("/video/").and_then(percent_decode).filter(|id| !id.is_empty()) else {
            return respond(&mut stream, 404, "ask for /video/<camera id>").await;
        };
        let number = |name: &str| request.query.get(name).and_then(|value| value.parse::<u32>().ok());
        let (Some(width), Some(height), Some(fps)) = (number("width"), number("height"), number("fps")) else {
            return respond(&mut stream, 400, "width, height and fps are required whole numbers").await;
        };
        if width % 2 != 0 || height % 2 != 0 || !(VIDEO_MIN_SIDE..=VIDEO_MAX_WIDTH).contains(&width)
            || !(VIDEO_MIN_SIDE..=VIDEO_MAX_HEIGHT).contains(&height) {
            return respond(&mut stream, 400, "the picture must be an even size from 16x16 to 3840x2160").await;
        }
        if !(1..=MAX_VIDEO_FPS).contains(&fps) {
            return respond(&mut stream, 400, "fps must be from 1 to 120").await;
        }
        if self.inner.fleet.camera(&camera_id).await.is_none() {
            return respond(&mut stream, 404, "that camera is not registered with the renderer").await;
        }
        let (tx, rx) = mpsc::channel(FEED_DEPTH);
        let feed = Arc::new(Feed {
            id: self.inner.next_id.fetch_add(1, Ordering::Relaxed),
            camera_id: camera_id.clone(), width, height, fps, tx,
            state: Mutex::new(FeedState { stats: FeedStats {
                camera_id, width, height, fps, started_unix: unix_now(), ..Default::default() }, ..Default::default() }),
        });
        feed.state.lock().unwrap_or_else(|p| p.into_inner()).stats.feed = feed.id;
        let admitted = {
            let mut board = self.board();
            if board.feeds.len() >= MAX_FEEDS {
                false
            } else {
                board.feeds.push(Arc::clone(&feed));
                if board.clocks.insert(fps) {
                    let hub = self.clone();
                    tokio::spawn(async move { hub.clock(fps).await; });
                }
                true
            }
        };
        if !admitted {
            return respond(&mut stream, 503, "too many cameras are being read at once").await;
        }
        info!(feed = feed.id, camera = %feed.camera_id, width, height, fps, "camera video feed started");
        let head = format!("HTTP/1.1 200 OK\r\nContent-Type: video/x-raw\r\nX-PubCast-Video: rgba {width}x{height} {fps}fps\r\n\
                            Cache-Control: no-store\r\nConnection: close\r\n\r\n");
        let ended = if stream.write_all(head.as_bytes()).await.is_err() {
            "the reader hung up before the first picture".to_string()
        } else {
            write_pictures(&mut stream, rx, shutdown).await
        };
        let mut board = self.board();
        board.feeds.retain(|other| other.id != feed.id);
        let mut stats = feed.stats();
        stats.ended_unix = Some(unix_now());
        stats.ended_because = Some(ended);
        info!(feed = stats.feed, written = stats.written, duplicated = stats.duplicated, dropped = stats.dropped,
              black = stats.black, "camera video feed ended: {}", stats.ended_because.as_deref().unwrap_or(""));
        board.finished.push(stats);
        let excess = board.finished.len().saturating_sub(64);
        board.finished.drain(..excess);
    }

    /// One clock per frame rate: draw every camera read at that rate, slot by slot.
    async fn clock(&self, fps: u32) {
        let period = Duration::from_secs_f64(1.0 / f64::from(fps));
        let epoch = self.inner.epoch;
        let since = epoch.elapsed().as_secs_f64() / period.as_secs_f64();
        let first = epoch + period.mul_f64(since.floor() + 1.0);
        let mut interval = time::interval_at(time::Instant::from_std(first), period);
        interval.set_missed_tick_behavior(MissedTickBehavior::Skip);
        loop {
            let due = interval.tick().await.into_std();
            let slot = (due.saturating_duration_since(epoch).as_secs_f64() / period.as_secs_f64()).round() as u64;
            let slot_at = epoch + period.mul_f64(slot as f64);
            let slot_unix = self.inner.epoch_unix + period.as_secs_f64() * slot as f64;
            let feeds: Vec<Arc<Feed>> = {
                let mut board = self.board();
                let feeds: Vec<Arc<Feed>> = board.feeds.iter()
                    .filter(|feed| feed.fps == fps && !feed.tx.is_closed()).cloned().collect();
                if feeds.is_empty() {
                    board.clocks.remove(&fps);
                    return;
                }
                feeds
            };
            // Each distinct camera and size is drawn once, whoever reads it.
            let mut wanted: Vec<(String, u32, u32)> = Vec::new();
            for feed in &feeds {
                let job = (feed.camera_id.clone(), feed.width, feed.height);
                if !wanted.contains(&job) {
                    wanted.push(job);
                }
            }
            let mut jobs = Vec::new();
            let mut missing: HashMap<String, String> = HashMap::new();
            for (camera_id, width, height) in &wanted {
                match self.inner.fleet.camera(camera_id).await {
                    Some(camera) => jobs.push(VideoJob { camera, width: *width, height: *height }),
                    None => { missing.insert(camera_id.clone(), "the camera is no longer registered".into()); }
                }
            }
            let scene = Arc::new(match self.inner.painter.stages.current().await {
                Some(stage) => {
                    let seconds = slot_at.saturating_duration_since(stage.since).as_secs_f32();
                    let mocap = self.inner.registry.live_poses(MOCAP_FRESH).await;
                    VideoScene::Stage { stage, seconds, mocap }
                }
                None => VideoScene::Blocks(self.inner.registry.observe(slot).await),
            });
            let drawn = if jobs.is_empty() {
                Ok(Vec::new())
            } else {
                self.inner.painter.renderer.render_video(jobs.clone(), scene).await
            };
            let mut pictures: HashMap<(String, u32, u32), Result<Arc<Vec<u8>>, String>> = HashMap::new();
            match drawn {
                Ok(results) => {
                    for (job, result) in jobs.iter().zip(results) {
                        pictures.insert((job.camera.camera_id.clone(), job.width, job.height),
                                        result.map(Arc::new).map_err(|error| format!("{error:#}")));
                    }
                }
                Err(error) => {
                    let reason = format!("{error:#}");
                    for job in &jobs {
                        pictures.insert((job.camera.camera_id.clone(), job.width, job.height), Err(reason.clone()));
                    }
                }
            }
            for feed in &feeds {
                let key = (feed.camera_id.clone(), feed.width, feed.height);
                match pictures.get(&key) {
                    Some(Ok(picture)) => feed.offer(slot, slot_unix, Arc::clone(picture), None),
                    other => {
                        let reason = match other {
                            Some(Err(reason)) => reason.clone(),
                            _ => missing.get(&feed.camera_id).cloned().unwrap_or_else(|| "not drawn".into()),
                        };
                        feed.offer(slot, slot_unix, black(feed.width, feed.height), Some(&reason));
                    }
                }
            }
        }
    }
}

async fn write_pictures(stream: &mut TcpStream, mut rx: mpsc::Receiver<Delivery>,
                        mut shutdown: broadcast::Receiver<()>) -> String {
    let mut last: Option<Arc<Vec<u8>>> = None;
    loop {
        tokio::select! {
            delivery = rx.recv() => {
                let Some(delivery) = delivery else { return "the renderer stopped the feed".into() };
                if let Some(previous) = last.as_ref() {
                    for _ in 0..delivery.fill {
                        if stream.write_all(previous).await.is_err() {
                            return "the reader hung up".into();
                        }
                    }
                }
                if stream.write_all(&delivery.picture).await.is_err() {
                    return "the reader hung up".into();
                }
                last = Some(delivery.picture);
            }
            _ = shutdown.recv() => return "the renderer is shutting down".into(),
        }
    }
}

fn black(width: u32, height: u32) -> Arc<Vec<u8>> {
    let mut picture = vec![0u8; (width * height * 4) as usize];
    for alpha in picture.iter_mut().skip(3).step_by(4) {
        *alpha = 255;
    }
    Arc::new(picture)
}

struct HttpRequest {
    method: String,
    path: String,
    query: HashMap<String, String>,
    headers: HashMap<String, String>,
}

async fn read_request(stream: &mut TcpStream) -> Result<HttpRequest, String> {
    let mut bytes = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    while !bytes.windows(4).any(|window| window == b"\r\n\r\n") {
        if bytes.len() > REQUEST_LIMIT {
            return Err("the request is too large".into());
        }
        let read = stream.read(&mut chunk).await.map_err(|error| error.to_string())?;
        if read == 0 {
            return Err("the request ended early".into());
        }
        bytes.extend_from_slice(&chunk[..read]);
    }
    let text = String::from_utf8_lossy(&bytes);
    let mut lines = text.split("\r\n");
    let mut first = lines.next().unwrap_or("").split(' ');
    let method = first.next().unwrap_or("").to_string();
    let target = first.next().unwrap_or("");
    let (path, query_text) = target.split_once('?').unwrap_or((target, ""));
    let query = query_text.split('&').filter_map(|pair| pair.split_once('='))
        .map(|(name, value)| (name.to_string(), value.to_string())).collect();
    let headers = lines.take_while(|line| !line.is_empty()).filter_map(|line| line.split_once(':'))
        .map(|(name, value)| (name.trim().to_ascii_lowercase(), value.trim().to_string())).collect();
    Ok(HttpRequest { method, path: path.to_string(), query, headers })
}

async fn respond(stream: &mut TcpStream, status: u16, reason: &str) {
    let title = match status { 400 => "Bad Request", 403 => "Forbidden", 404 => "Not Found",
                               405 => "Method Not Allowed", 408 => "Request Timeout", _ => "Service Unavailable" };
    let head = format!("HTTP/1.1 {status} {title}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\n\
                        Connection: close\r\n\r\n{reason}", reason.len());
    let _ = stream.write_all(head.as_bytes()).await;
}

fn percent_decode(text: &str) -> Option<String> {
    let bytes = text.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut index = 0;
    while index < bytes.len() {
        if bytes[index] == b'%' {
            let hex = std::str::from_utf8(bytes.get(index + 1..index + 3)?).ok()?;
            out.push(u8::from_str_radix(hex, 16).ok()?);
            index += 3;
        } else {
            out.push(bytes[index]);
            index += 1;
        }
    }
    String::from_utf8(out).ok()
}

/// Compare digests, so the time taken says nothing about how much of the key was right.
fn same_secret(presented: &str, expected: &str) -> bool {
    let (a, b) = (Sha256::digest(presented.as_bytes()), Sha256::digest(expected.as_bytes()));
    a.iter().zip(b.iter()).fold(0u8, |acc, (x, y)| acc | (x ^ y)) == 0 && !presented.is_empty()
}

/// 256 bits from the operating system's randomness (std seeds `RandomState` from it), hashed.
fn random_key() -> String {
    use std::collections::hash_map::RandomState;
    use std::hash::{BuildHasher, Hasher};
    let mut digest = Sha256::new();
    for round in 0..8u64 {
        let mut hasher = RandomState::new().build_hasher();
        hasher.write_u64(round);
        hasher.write_u128(SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_nanos());
        digest.update(hasher.finish().to_le_bytes());
    }
    digest.update(std::process::id().to_le_bytes());
    format!("{:x}", digest.finalize())
}

fn unix_now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs_f64()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn percent_decoding_and_secret_comparison() {
        assert_eq!(percent_decode("rust_cam_1").as_deref(), Some("rust_cam_1"));
        assert_eq!(percent_decode("cam%201").as_deref(), Some("cam 1"));
        assert_eq!(percent_decode("bad%2"), None);
        assert!(same_secret("abc", "abc"));
        assert!(!same_secret("abd", "abc"));
        assert!(!same_secret("", ""));
        assert_ne!(random_key(), random_key());
        assert_eq!(random_key().len(), 64);
    }

    #[test]
    fn black_is_opaque_rgba() {
        let picture = black(4, 2);
        assert_eq!(picture.len(), 32);
        assert!(picture.chunks_exact(4).all(|pixel| pixel == [0, 0, 0, 255]));
    }

    fn feed(depth: usize) -> (Feed, mpsc::Receiver<Delivery>) {
        let (tx, rx) = mpsc::channel(depth);
        (Feed { id: 1, camera_id: "c".into(), width: 2, height: 2, fps: 30, tx, state: Mutex::new(FeedState::default()) }, rx)
    }

    #[test]
    fn slots_the_clock_missed_are_filled_and_slots_the_reader_missed_are_repeated() {
        let (feed, mut rx) = feed(2);
        let picture = black(2, 2);
        feed.offer(10, 0.0, picture.clone(), None);
        feed.offer(13, 0.0, picture.clone(), None);          // the clock skipped 11 and 12
        assert_eq!(rx.try_recv().unwrap().fill, 0);
        assert_eq!(rx.try_recv().unwrap().fill, 2);
        feed.offer(14, 0.0, picture.clone(), None);
        feed.offer(15, 0.0, picture.clone(), None);
        feed.offer(16, 0.0, picture.clone(), Some("gone"));   // the reader holds two: not delivered
        let stats = feed.stats();
        assert_eq!((stats.written, stats.duplicated, stats.dropped, stats.drawn, stats.black), (6, 2, 1, 4, 0));
        assert_eq!(stats.first_slot, Some(10));
        let _ = rx.try_recv();
        feed.offer(18, 0.0, picture, Some("gone"));          // 17 skipped by the clock
        let _ = rx.try_recv();
        let delivered = rx.try_recv().unwrap();
        // 16 (undelivered) and 17 (skipped) are both repeats, so slots 10..=18 are all written.
        assert_eq!(delivered.fill, 2);
        let stats = feed.stats();
        assert_eq!((stats.written, stats.duplicated, stats.black), (9, 4, 1));
    }
}

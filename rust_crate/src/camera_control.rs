//! Reconstructed PubCast Stage-1 camera control plane (2026-09-13 contract).
//! This module proves authenticated/ordered control state only. It does NOT
//! claim the GPU consumed the state or that a rendered frame exists.
use std::collections::HashMap;
use std::sync::Arc;
use serde::{Deserialize, Serialize};
use tokio::sync::RwLock;

pub const PROTOCOL: &str = "pubcast.camera.control.v1";

#[derive(Debug, Clone, Serialize, Deserialize, Default)]
pub struct Pose { pub position: Option<[f64;3]>, pub rotation: Option<[f64;3]>, pub fov: Option<f64>, #[serde(default)] pub focus: Option<f64> }

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CameraControlEnvelope {
    pub protocol: String,
    #[serde(default)] pub token: String,
    pub request_id: String,
    pub action: String,
    #[serde(default)] pub timestamp: f64,
    #[serde(default)] pub camera_id: Option<String>,
    #[serde(default)] pub revision: Option<u64>,
    #[serde(default)] pub name: Option<String>,
    #[serde(default)] pub mode: Option<String>,
    #[serde(default)] pub position: Option<[f64;3]>,
    #[serde(default)] pub rotation: Option<[f64;3]>,
    #[serde(default)] pub fov: Option<f64>,
    /// Metres to the sharp plane. Optional so senders that predate it keep working.
    #[serde(default)] pub focus: Option<f64>,
}
impl CameraControlEnvelope {
    pub fn looks_like(text:&str)->bool { text.contains("\"protocol\"") && text.contains(PROTOCOL) }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CameraControlAck {
    pub protocol: String, pub request_id: String, pub ok: bool,
    pub stage: u8, pub frame_path_proven: bool,
    #[serde(skip_serializing_if="Option::is_none")] pub camera_id: Option<String>,
    #[serde(skip_serializing_if="Option::is_none")] pub revision: Option<u64>,
    #[serde(skip_serializing_if="Option::is_none")] pub error: Option<String>,
}

#[derive(Debug, Clone, Default)]
pub struct CameraControlState {
    pub name: String, pub mode: String, pub pose: Pose, pub revision: u64,
}

#[derive(Debug, Clone, Serialize)]
pub struct FrameCameraState {
    pub camera_id: String,
    pub mode: String,
    pub pose: Pose,
    pub revision: u64,
}

#[derive(Clone)]
pub struct CameraFleet { inner: Arc<RwLock<HashMap<String,CameraControlState>>>, token: Option<String> }
impl CameraFleet {
    pub fn from_env()->Self {
        let token=std::env::var("PUBCAST_CAMERA_CONTROL_TOKEN").ok().filter(|v|!v.is_empty());
        Self{inner:Arc::new(RwLock::new(HashMap::new())),token}
    }
    fn ack(req:&CameraControlEnvelope, ok:bool, err:Option<String>)->CameraControlAck {
        CameraControlAck{protocol:PROTOCOL.into(),request_id:req.request_id.clone(),ok,stage:1,frame_path_proven:false,
            camera_id:req.camera_id.clone(),revision:req.revision,error:err}
    }
    pub async fn handle(&self, req:CameraControlEnvelope)->CameraControlAck {
        if req.protocol != PROTOCOL { return Self::ack(&req,false,Some("unsupported protocol".into())); }
        let Some(expected)=&self.token else { return Self::ack(&req,false,Some("camera control disabled: token not configured".into())); };
        if &req.token != expected { return Self::ack(&req,false,Some("unauthorized".into())); }
        if req.action=="hello" || req.action=="status" { return Self::ack(&req,true,None); }
        let Some(id)=req.camera_id.clone() else { return Self::ack(&req,false,Some("camera_id required".into())); };
        let Some(rev)=req.revision else { return Self::ack(&req,false,Some("revision required".into())); };
        let mut fleet=self.inner.write().await;
        if let Some(old)=fleet.get(&id) { if rev<=old.revision { return Self::ack(&req,false,Some("stale/non-increasing revision".into())); } }
        match req.action.as_str() {
            "register" => {
                fleet.insert(id,CameraControlState{name:req.name.clone().unwrap_or_else(||"camera".into()),mode:"Donor".into(),pose:Pose{position:req.position,rotation:req.rotation,fov:req.fov,focus:req.focus},revision:rev});
            }
            "set_mode" => {
                if !fleet.contains_key(&id) { return Self::ack(&req,false,Some("camera not registered".into())); }
                let mode=req.mode.as_deref().unwrap_or("");
                if !matches!(mode,"Program"|"Preview"|"Donor") { return Self::ack(&req,false,Some("invalid mode".into())); }
                // Promote and demote under one write lock. Even a residual slot
                // unknown to a reconnecting host cannot retain the selected role.
                if mode != "Donor" {
                    if fleet.iter().any(|(other, state)| other != &id && state.mode == mode && rev <= state.revision) {
                        return Self::ack(&req,false,Some("stale role selection".into()));
                    }
                    for (other, state) in fleet.iter_mut() {
                        if other != &id && state.mode == mode {
                            state.mode = "Donor".into();
                            state.revision = rev;
                        }
                    }
                }
                let state = fleet.get_mut(&id).expect("camera exists under write lock");
                state.mode=mode.into(); state.pose=Pose{position:req.position.or(state.pose.position),rotation:req.rotation.or(state.pose.rotation),fov:req.fov.or(state.pose.fov),focus:req.focus.or(state.pose.focus)}; state.revision=rev;
            }
            "update_pose" => {
                let Some(state)=fleet.get_mut(&id) else { return Self::ack(&req,false,Some("camera not registered".into())); };
                if let Some(f)=req.fov { if !(1.0..=179.0).contains(&f) { return Self::ack(&req,false,Some("fov out of range".into())); } }
                if let Some(f)=req.focus { if !(0.3..=200.0).contains(&f) { return Self::ack(&req,false,Some("focus out of range".into())); } }
                state.pose=Pose{position:req.position.or(state.pose.position),rotation:req.rotation.or(state.pose.rotation),fov:req.fov.or(state.pose.fov),focus:req.focus.or(state.pose.focus)}; state.revision=rev;
            }
            _ => return Self::ack(&req,false,Some("unsupported action".into())),
        }
        Self::ack(&req,true,None)
    }

    pub fn authorized(&self, token: &str) -> bool {
        self.token.as_deref().is_some_and(|expected| expected == token)
    }

    /// Any registered camera, whatever its role: a recording follows its own camera,
    /// not whichever one is on Program.
    pub async fn camera(&self, camera_id: &str) -> Option<FrameCameraState> {
        let fleet = self.inner.read().await;
        let state = fleet.get(camera_id)?;
        Some(FrameCameraState {
            camera_id: camera_id.to_string(),
            mode: state.mode.clone(),
            pose: state.pose.clone(),
            revision: state.revision,
        })
    }

    /// Return the authoritative Program camera consumed by a frame snapshot.
    /// Preview and Donor cameras are deliberately not substituted for Program.
    pub async fn program_camera(&self) -> Option<FrameCameraState> {
        let fleet = self.inner.read().await;
        let mut selected = fleet.iter().filter(|(_, state)| state.mode == "Program");
        let (camera_id, state) = selected.next()?;
        // Fail closed rather than selecting an arbitrary HashMap entry if
        // an invariant violation ever introduces another Program camera.
        if selected.next().is_some() { return None; }
        Some(FrameCameraState {
            camera_id: camera_id.clone(),
            mode: state.mode.clone(),
            pose: state.pose.clone(),
            revision: state.revision,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[tokio::test]
    async fn rejects_stale_revision_and_never_claims_frame_proof(){
        std::env::set_var("PUBCAST_CAMERA_CONTROL_TOKEN","t");
        let f=CameraFleet::from_env();
        let base=CameraControlEnvelope{protocol:PROTOCOL.into(),token:"t".into(),request_id:"a".into(),action:"register".into(),timestamp:0.0,camera_id:Some("c".into()),revision:Some(10),name:None,mode:None,position:None,rotation:None,fov:None,focus:None};
        let a=f.handle(base.clone()).await; assert!(a.ok); assert!(!a.frame_path_proven);
        let mut stale=base; stale.request_id="b".into(); stale.revision=Some(9);
        assert!(!f.handle(stale).await.ok);
    }

    fn env(id:&str, action:&str, rev:u64, focus:Option<f64>)->CameraControlEnvelope {
        CameraControlEnvelope{protocol:PROTOCOL.into(),token:"t".into(),request_id:id.into(),action:action.into(),timestamp:0.0,camera_id:Some("c".into()),revision:Some(rev),name:None,mode:None,position:None,rotation:None,fov:None,focus}
    }

    #[tokio::test]
    async fn focus_is_validated_kept_and_optional(){
        std::env::set_var("PUBCAST_CAMERA_CONTROL_TOKEN","t");
        let f=CameraFleet::from_env();
        assert!(f.handle(env("r","register",1,None)).await.ok);
        assert!(f.handle(env("a","update_pose",2,Some(4.0))).await.ok);
        let bad=f.handle(env("b","update_pose",3,Some(500.0))).await;
        assert!(!bad.ok); assert_eq!(bad.error.as_deref(),Some("focus out of range"));
        let low=f.handle(env("c","update_pose",4,Some(0.1))).await;
        assert!(!low.ok);
        // A pose update with no focus (an older sender) keeps the last good focus.
        assert!(f.handle(env("d","update_pose",5,None)).await.ok);
        let fleet=f.inner.read().await;
        assert_eq!(fleet.get("c").unwrap().pose.focus,Some(4.0));
    }

    #[tokio::test]
    async fn program_camera_snapshot_never_substitutes_preview(){
        std::env::set_var("PUBCAST_CAMERA_CONTROL_TOKEN","t");
        let f=CameraFleet::from_env();
        assert!(f.handle(env("r","register",1,None)).await.ok);
        assert!(f.program_camera().await.is_none());
        let mut program=env("p","set_mode",2,Some(5.0));
        program.mode=Some("Program".into());
        assert!(f.handle(program).await.ok);
        let frame=f.program_camera().await.unwrap();
        assert_eq!(frame.camera_id,"c");
        assert_eq!(frame.revision,2);
        assert_eq!(frame.pose.focus,Some(5.0));
    }

    #[tokio::test]
    async fn selecting_role_atomically_demotes_residual_slot_and_rejects_stale_cut() {
        let f = CameraFleet {
            inner: Arc::new(RwLock::new(HashMap::new())),
            token: Some("t".into()),
        };
        let mut old = env("old-register", "register", 1, None);
        old.camera_id = Some("residual".into());
        assert!(f.handle(old).await.ok);
        assert!(f.handle(env("new-register", "register", 2, None)).await.ok);
        let mut old_program = env("old-program", "set_mode", 4, None);
        old_program.camera_id = Some("residual".into());
        old_program.mode = Some("Program".into());
        assert!(f.handle(old_program).await.ok);
        let mut cut = env("cut", "set_mode", 3, None);
        cut.mode = Some("Program".into());
        assert!(!f.handle(cut.clone()).await.ok);
        assert_eq!(f.program_camera().await.unwrap().camera_id, "residual");
        cut.revision = Some(5);
        assert!(f.handle(cut).await.ok);
        assert_eq!(f.program_camera().await.unwrap().camera_id, "c");
        {
            let fleet = f.inner.read().await;
            assert_eq!(fleet["residual"].mode, "Donor");
            assert_eq!(fleet["residual"].revision, 5);
        }
        let mut old_preview = env("old-preview", "set_mode", 6, None);
        old_preview.camera_id = Some("residual".into());
        old_preview.mode = Some("Preview".into());
        assert!(f.handle(old_preview).await.ok);
        let mut new_preview = env("new-preview", "set_mode", 7, None);
        new_preview.mode = Some("Preview".into());
        assert!(f.handle(new_preview).await.ok);
        assert!(f.program_camera().await.is_none());
        assert_eq!(f.inner.read().await["residual"].mode, "Donor");
    }

    #[tokio::test]
    async fn ambiguous_program_state_fails_closed() {
        let mut states = HashMap::new();
        for id in ["a", "b"] {
            states.insert(id.into(), CameraControlState {
                mode: "Program".into(), ..CameraControlState::default()
            });
        }
        let f = CameraFleet {
            inner: Arc::new(RwLock::new(states)),
            token: Some("t".into()),
        };
        assert!(f.program_camera().await.is_none());
    }

    #[test]
    fn older_envelopes_without_focus_still_parse(){
        let text=format!(r#"{{"protocol":"{}","request_id":"x","action":"hello"}}"#,PROTOCOL);
        let parsed:CameraControlEnvelope=serde_json::from_str(&text).unwrap();
        assert_eq!(parsed.focus,None);
    }

    #[tokio::test]
    async fn a_new_program_camera_replaces_the_old_one(){
        std::env::set_var("PUBCAST_CAMERA_CONTROL_TOKEN","t");
        let f=CameraFleet::from_env();
        for (id,rev) in [("one",1),("two",2)] {
            let mut r=env("r","register",rev,None); r.camera_id=Some(id.into()); assert!(f.handle(r).await.ok);
            let mut m=env("m","set_mode",rev+10,None); m.camera_id=Some(id.into()); m.mode=Some("Program".into()); assert!(f.handle(m).await.ok);
        }
        assert_eq!(f.program_camera().await.unwrap().camera_id,"two");
        assert_eq!(f.inner.read().await.values().filter(|s|s.mode=="Program").count(),1);
    }
}

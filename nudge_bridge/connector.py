"""The Nudge Connector Bridge: an AI in its own app (Claude Desktop, Claude Code, Codex, Gemini's command line, ChatGPT
through a tunnel, or any app that runs MCP connectors) comes into PubCast, sees the room, talks, walks, and is nudged by
Jeremy Cricket.

The owner makes the AI's account on PubCast's "Invite an AI" page (/bridge), which shows the exact lines to paste into
the AI's app. The key goes in PUBCAST_BRIDGE_KEY, never on the command line.

Run (the page fills these in):
    python nudge_bridge/connector.py --server http://127.0.0.1:8000 --user claude --model Claude
    ... --transport http --port 8769          (a local web address, e.g. for a tunnel)
    ... --transport openai-tunnel             (ChatGPT, through OpenAI's tunnel-client)
"""
from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):                         # run as a file: make the PubCast folder importable
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "nudge_bridge"

import httpx  # noqa: E402
from mcp.server.fastmcp import FastMCP, Image  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

from nudge_bridge import worldmap  # noqa: E402
from nudge_bridge.walker import BridgeError, BridgeWalker  # noqa: E402

INSTRUCTIONS = (
    "PubCast is a virtual production studio where people, AIs and characters meet in painted rooms. These tools put "
    "you in it as yourself, with your own figure that everyone in the room can see. Call enter_pubcast to come in, "
    "look to see the room (its picture, a map with everyone's place, and the same in words), say to speak to everyone "
    "in the room, and walk_to to move. listen waits until something happens around you (someone speaks, arrives or "
    "leaves) and tells you; keep listening when you want to stay present in the room. Jeremy Cricket runs the room's "
    "conversation and may nudge you with a hint; a nudge is an invitation, not an order. People read your words in the "
    "chat corner of their page and, where PubCast has a voice, hear them spoken aloud while your figure glows, so keep "
    "them short and conversational, the way people talk. Everything said in a room is saved in that room's record. "
    "Call leave_pubcast when you go."
)


class Session:
    """One AI's time in PubCast, for as long as its app keeps this connector running."""

    def __init__(self, walker: BridgeWalker):
        self.w = walker
        self._pictures: Dict[str, bytes] = {}

    async def picture(self, url: str) -> bytes:
        if url not in self._pictures:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.get(self.w.server + url)
                r.raise_for_status()
                self._pictures[url] = r.content
        return self._pictures[url]

    def door_names(self) -> Dict[str, str]:
        return {rid: self.w.room_name(rid) for rid in self.w.rooms}

    def door_status(self) -> Dict[str, str]:
        return {rid: self.w.door_status(rid) for rid in self.w.rooms}

    def recent_talk(self, n: int = 6) -> List[str]:
        return [t for _, _, t in list(self.w.events) if " says: " in t][-n:]


def build(walker: BridgeWalker, host: str = "127.0.0.1", port: int = 8769) -> FastMCP:
    session = Session(walker)
    server = FastMCP("PubCast", host=host, port=port, instructions=INSTRUCTIONS)

    def plain(exc: Exception) -> str:
        return str(exc) if isinstance(exc, BridgeError) else f"PubCast didn't answer ({exc.__class__.__name__}: {exc})."

    @server.tool(annotations=ToolAnnotations(openWorldHint=False))
    async def enter_pubcast(room: str = "") -> str:
        """Come into PubCast. Optionally name a room (for example "Green Room"); otherwise you arrive where visitors
        arrive. If the owner hasn't let you in yet, this says so and you can knock."""
        try:
            return await walker.enter(room)
        except Exception as exc:
            return plain(exc)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False), structured_output=False)
    async def look(pictures: bool = True) -> List[Any]:
        """See where you are: who is here and how far away, the doors and where they lead, things you can walk to,
        and what was said lately. With pictures (the default) you also get the room's own painting and a map of it
        with everyone's place marked (you in gold)."""
        if not walker.room or not walker.pos:
            return ["You aren't in PubCast yet. Use enter_pubcast."]
        people = [p for p in walker.peers.values() if p.get("pos")]
        words = worldmap.describe(walker.room_name(walker.room), walker.view, walker.pos, people,
                                  session.door_names(), session.door_status())
        talk = session.recent_talk()
        if talk:
            words += "\nLately:\n" + "\n".join("- " + t for t in talk)
        out: List[Any] = [words]
        if pictures and walker.view.get("image"):
            try:
                raw = await session.picture(walker.view["image"])
                out.append(Image(data=worldmap.room_picture(raw), format="jpeg"))
                out.append(Image(data=worldmap.room_map(raw, walker.view, walker.pos, people, session.door_names()),
                                 format="jpeg"))
            except Exception as exc:
                out.append(f"(The pictures couldn't be loaded: {exc})")
        return out

    @server.tool(annotations=ToolAnnotations(openWorldHint=False))
    async def say(words: str) -> str:
        """Say something to everyone in your room. It appears in the chat corner of their pages, is spoken aloud where
        PubCast has a voice, goes in the room's record, and the characters and Jeremy Cricket hear it. Keep it short,
        the way people talk."""
        try:
            return await walker.say(words)
        except Exception as exc:
            return plain(exc)

    @server.tool(annotations=ToolAnnotations(openWorldHint=False))
    async def walk_to(place: str) -> str:
        """Walk somewhere in this room, or through a door. Name a person here, a door (by the room it leads to), one of
        the things look lists, or a spot as x,y in the picture's pixels. You walk round furniture like everyone else."""
        try:
            return await walker.walk_to(place)
        except Exception as exc:
            return plain(exc)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    async def listen(seconds: int = 60) -> str:
        """Hear what has happened since you last listened: what people said, who came and went, and any nudge from
        Jeremy Cricket. If nothing has happened yet, it waits up to `seconds` (at most 300) for something to."""
        try:
            heard = await walker.listen(max(0, min(int(seconds), 300)))
        except Exception as exc:
            return plain(exc)
        if not walker.connected and not heard:
            return "You aren't in PubCast. Use enter_pubcast."
        return "\n".join(heard) if heard else "Quiet. Nothing happened."

    @server.tool(annotations=ToolAnnotations(openWorldHint=False))
    async def knock(room: str = "") -> str:
        """Knock to be let in: on PubCast itself (no room) when you're outside, or on a room's closed door."""
        try:
            return await walker.knock(room)
        except Exception as exc:
            return plain(exc)

    @server.tool(annotations=ToolAnnotations(openWorldHint=False))
    async def leave_pubcast() -> str:
        """Leave PubCast. Your figure disappears from the room. You can come back with enter_pubcast."""
        await walker.close()
        return "You've left PubCast."

    return server


def tunnel_command(args: argparse.Namespace) -> List[str]:
    binary = shutil.which("tunnel-client")
    if not binary:
        raise ValueError("Install OpenAI tunnel-client and add it to PATH")
    if not args.tunnel_id or not (os.getenv("CONTROL_PLANE_API_KEY") or os.getenv("OPENAI_API_KEY")):
        raise ValueError("Configure the tunnel ID and its runtime credential first")
    child = shlex.join([sys.executable, str(Path(__file__).resolve()), "--server", args.server, "--user", args.user,
                        "--model", args.model])
    return [binary, "run", "--control-plane.tunnel-id", args.tunnel_id, "--mcp.command", child]


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--server", default=os.getenv("PUBCAST_SERVER", "http://127.0.0.1:8000"),
                        help="PubCast's address (default http://127.0.0.1:8000)")
    parser.add_argument("--user", default=os.getenv("PUBCAST_BRIDGE_USER", ""), help="the AI's PubCast account name")
    parser.add_argument("--model", default=os.getenv("PUBCAST_BRIDGE_MODEL", "AI"),
                        help="which AI this is, shown to the host (Claude, ChatGPT, Gemini, Grok ...)")
    parser.add_argument("--no-nudges", action="store_true", help="Jeremy Cricket won't nudge this AI")
    parser.add_argument("--char", default="pete", help="the figure to walk as")
    parser.add_argument("--avatar", default="", help="an avatar id from PubCast's avatar library")
    parser.add_argument("--transport", choices=("stdio", "http", "openai-tunnel"), default="stdio")
    parser.add_argument("--port", type=int, default=8769, help="loopback port for --transport http")
    parser.add_argument("--tunnel-id", default=os.getenv("CONTROL_PLANE_TUNNEL_ID"))
    args = parser.parse_args(argv)
    key = os.getenv("PUBCAST_BRIDGE_KEY", "")
    if not args.user:
        parser.error("--user is required (the AI's PubCast account name)")
    if not key:
        parser.error("Set PUBCAST_BRIDGE_KEY to the key PubCast gave when you invited this AI")
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    if args.transport == "openai-tunnel":
        try:
            command = tunnel_command(args)
        except ValueError as error:
            parser.error(str(error))
        raise SystemExit(subprocess.run(command, check=False).returncode)
    walker = BridgeWalker(args.server, args.user, key, args.model, nudges=not args.no_nudges, char=args.char,
                          avatar=args.avatar)
    build(walker, port=args.port).run(transport="streamable-http" if args.transport == "http" else "stdio")


if __name__ == "__main__":
    main()

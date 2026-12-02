"""TEST HARNESS ONLY (not part of PubCast). Sandbox stand-in for llama.cpp's llama-server.

PubCast's local provider (modules/openai_compatible_provider.py) checks every prompt against the
model's exact chat template and tokenizer using llama-server's /apply-template and /tokenize
endpoints. The sandbox could not build llama-server, so the model runs under llama-cpp-python's
server, which lacks those two endpoints. This shim answers them from the SAME .gguf file's own
chat template and tokenizer, and passes /v1/* through to the llama-cpp-python server unchanged.

Usage: python llama_server_endpoints_shim.py <model.gguf> <upstream_base> <port> <api_key>
"""
import sys

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from llama_cpp import Llama
from llama_cpp.llama_chat_format import Jinja2ChatFormatter

MODEL, UPSTREAM, PORT, KEY = sys.argv[1], sys.argv[2].rstrip("/"), int(sys.argv[3]), sys.argv[4]
vocab = Llama(model_path=MODEL, vocab_only=True, verbose=False)
template = vocab.metadata["tokenizer.chat_template"]
bos = vocab._model.token_get_text(vocab.token_bos())
eos = vocab._model.token_get_text(vocab.token_eos())
formatter = Jinja2ChatFormatter(template=template, eos_token=eos, bos_token=bos, add_generation_prompt=True)
app = FastAPI()


def check(request: Request):
    if request.headers.get("authorization") != "Bearer " + KEY:
        raise HTTPException(401, "unauthorized")


@app.post("/apply-template")
async def apply_template(request: Request):
    check(request)
    body = await request.json()
    rendered = formatter(messages=body["messages"])
    return {"prompt": rendered.prompt}


@app.post("/tokenize")
async def tokenize(request: Request):
    check(request)
    body = await request.json()
    ids = vocab.tokenize(body["content"].encode("utf-8"), add_bos=bool(body.get("add_special", True)),
                         special=bool(body.get("parse_special", True)))
    return {"tokens": [int(t) for t in ids]}


@app.api_route("/v1/{path:path}", methods=["GET", "POST"])
async def passthrough(path: str, request: Request):
    headers = {k: v for k, v in request.headers.items() if k.lower() in {"authorization", "content-type"}}
    client = httpx.AsyncClient(timeout=None)
    upstream = client.build_request(request.method, f"{UPSTREAM}/v1/{path}", headers=headers,
                                    content=await request.body())
    response = await client.send(upstream, stream=True)

    async def body():
        try:
            async for chunk in response.aiter_raw():
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(body(), status_code=response.status_code,
                             media_type=response.headers.get("content-type"))


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")

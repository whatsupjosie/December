// 2i inside PubCast sends a signed-out visitor to PubCast's sign-in and back. These guard the two
// things that made that return open an empty manuscript (found by tools/twoi_checks/desktop_app_probe.py,
// 2026-12-16): the placeholder id must not be written into the address before the owner is known,
// and a browser with no notes for the account must open the account's latest saved manuscript.
const {test}=require("node:test"),a=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const src=fs.readFileSync(path.join(__dirname,"../2i/2i-assets/reach.js"),"utf8");
const start=src.indexOf("function pinEditorDocument() {");
const pinSource=src.slice(start,src.indexOf("\n}\n",start)+3);

function pin({serverReady,networked=true}){
  const calls=[];
  const location={href:"http://127.0.0.1:8000/2i"};
  const history={state:{},replaceState:(state,title,url)=>calls.push(String(url||""))};
  Function("location","history","console",
    `let reachFileMode=null,networked=${networked},serverReady=${serverReady},documentId="placeholder",editorWriter="w";\n`+
    pinSource+"\npinEditorDocument();")(location,history,console);
  return calls;
}

test("before the owner is known, the address keeps no manuscript id",()=>{
  a.deepEqual(pin({serverReady:false}),[]);
});
test("once the owner is known, the open manuscript is pinned in the address",()=>{
  a.deepEqual(pin({serverReady:true}),["http://127.0.0.1:8000/2i?document=placeholder"]);
});
test("a browser new to the account opens its latest saved manuscript before calling it new",()=>{
  const begin=src.indexOf("async function startReach()");
  const body=src.slice(begin,src.indexOf("\n}\n",begin));
  const list=body.indexOf("api('/api/writers-room/documents')");
  const fresh=body.indexOf("setSaveStatus('New manuscript · not yet saved')");
  a.ok(list>0,"startReach does not look for saved manuscripts");
  a.ok(fresh>list,"a blank manuscript is offered before the saved ones are looked for");
});

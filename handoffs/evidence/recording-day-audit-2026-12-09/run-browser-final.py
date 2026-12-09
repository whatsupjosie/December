"""Verify the final five browser recording tests without any observation plugin."""
from pathlib import Path
import datetime,hashlib,json,os,subprocess,sys,tempfile,xml.etree.ElementTree as ET
root=Path('/workspace/scratch/7b1ba44565f8');repo=root/'PubCast-day-audit-2026-12-09';evidence=root/'day-audit-evidence'
label=sys.argv[1]
if any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-_' for c in label):raise ValueError('invalid label')
record_file=evidence/(label+'-command.json');log=evidence/(label+'.txt')
if record_file.exists() or log.exists():raise ValueError('evidence already exists')
work=Path(tempfile.mkdtemp(prefix='pubcast-'+label+'-'))
files=['main.py','modules/production_routes.py','modules/recording.py','static/production25d_app.js','static/production25d_capture.js','static/production25d_storage.js','static/production25d_sources.js','tests/test_recording_integration_browser.py','tests/test_production25d_browser.py']
hashes={f:hashlib.sha256((repo/f).read_bytes()).hexdigest() for f in files}
env={'PLAYWRIGHT_BROWSERS_PATH':str(root/'day-audit-env/browsers'),'PUBCAST_DATA_DIR':str(work/'data'),'PUBCAST_ASSETS_DIR':str(work/'assets')}
command=[str(root/'day-audit-env/bin/python'),'-m','pytest','-q','-rs','tests/test_recording_integration_browser.py','--basetemp',str(work/'pytest'),'--junitxml',str(evidence/(label+'.xml'))]
record={'command':command,'environment':env,'cwd':str(repo),'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'status_at_start':subprocess.check_output(['git','status','--short'],cwd=repo,text=True),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files_sha256':hashes,'note':'Final full browser recording test file; no external observation plugin. Actual native-start precondition for delayed-delivery cases; existing500ms and1000ms limits and positive-media checks retained. Strong native-event-order case independently decodes saved video; empty durable journal remains explicit refusal.'}
record_file.write_text(json.dumps(record,indent=2))
with log.open('w') as stream:result=subprocess.run(command,cwd=repo,env={**os.environ,**env},stdout=stream,stderr=subprocess.STDOUT,timeout=240)
record['exit_code']=result.returncode;record['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();record['changed_during_run']=[f for f,sha in hashes.items() if hashlib.sha256((repo/f).read_bytes()).hexdigest()!=sha]
cases=ET.parse(evidence/(label+'.xml')).getroot().findall('.//testcase');record['junit']={'total':len(cases),'failed':sum(c.find('failure') is not None for c in cases),'errors':sum(c.find('error') is not None for c in cases),'skipped':sum(c.find('skipped') is not None for c in cases)};record['junit']['passed']=len(cases)-sum(record['junit'][k] for k in ['failed','errors','skipped'])
proofs=[p for p in (work/'pytest').glob('*/panic-native-event-order.json') if not p.parent.is_symlink()]
if len(proofs)==1:
 proof=evidence/(label+'-event-order.json');proof.write_bytes(proofs[0].read_bytes());record['native_event_proof']={'file':proof.name,'sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}
record_file.write_text(json.dumps(record,indent=2));print(log.read_text());print(json.dumps({k:v for k,v in record.items() if k not in {'command','environment','files_sha256'}},indent=2))
raise SystemExit(result.returncode)

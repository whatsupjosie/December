"""Run a scratch-only real-native-start precondition diagnostic."""
from pathlib import Path
import datetime,hashlib,json,os,subprocess,sys
root=Path('/workspace/scratch/7b1ba44565f8');repo=root/'PubCast-day-audit-2026-12-09';evidence=root/'day-audit-evidence'
label=sys.argv[1]
if any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-_' for c in label):raise ValueError('invalid label')
record_file=evidence/(label+'-command.json');log=evidence/(label+'.txt')
if record_file.exists() or log.exists():raise ValueError('evidence already exists')
files=['static/production25d_app.js','static/production25d_capture.js','static/production25d_storage.js','static/production25d_sources.js','tests/test_recording_integration_browser.py','tests/test_production25d_browser.py']
hashes={f:hashlib.sha256((repo/f).read_bytes()).hexdigest() for f in files}
env={'PLAYWRIGHT_BROWSERS_PATH':str(root/'day-audit-env/browsers'),'PUBCAST_DATA_DIR':str(evidence/(label+'-data')),'PUBCAST_ASSETS_DIR':str(evidence/(label+'-assets')),'PUBCAST_TRACE_DIR':str(evidence/(label+'-traces')),'PYTHONPATH':str(evidence)+os.pathsep+str(repo)}
scratch=evidence/'browser-start-precondition/test_recording_integration_browser.py'
command=[str(root/'day-audit-env/bin/python'),'-m','pytest','-q','-rs','-p','trace_recording_inputs',str(scratch)+'::test_short_stop_waits_for_native_media_and_commits_journal',str(scratch)+'::test_panic_interrupts_an_already_waiting_ordinary_stop',str(scratch)+'::test_panic_stops_the_encoder_without_waiting_for_any_timer','--basetemp',str(evidence/(label+'-work')),'--junitxml',str(evidence/(label+'.xml'))]
record={'command':command,'environment':env,'cwd':str(repo),'head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=repo,text=True).strip(),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'files_sha256':hashes,'scratch_test_sha256':hashlib.sha256(scratch.read_bytes()).hexdigest(),'note':'Scratch-only diagnostic adds real Program MediaRecorder start-event precondition for60-second-delivery cases and asserts zero delivered chunks. Existing500ms setup delay and1000ms stop limit retained. Input observer can affect scheduling. Repository source/tests untouched.'}
record_file.write_text(json.dumps(record,indent=2))
with log.open('w') as stream:result=subprocess.run(command,cwd=repo,env={**os.environ,**env},stdout=stream,stderr=subprocess.STDOUT,timeout=180)
record['scratch_test_unchanged']=hashlib.sha256(scratch.read_bytes()).hexdigest()==record['scratch_test_sha256'];record['exit_code']=result.returncode;record['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();record['changed_during_run']=[f for f,sha in hashes.items() if hashlib.sha256((repo/f).read_bytes()).hexdigest()!=sha]
record_file.write_text(json.dumps(record,indent=2));print(log.read_text());print(json.dumps({k:v for k,v in record.items() if k not in {'command','environment','files_sha256'}},indent=2))
raise SystemExit(result.returncode)

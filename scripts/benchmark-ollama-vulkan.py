#!/usr/bin/env python3
"""Short same-model comparison of the existing local worker with an isolated Vulkan worker."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

MODEL = 'qwen2.5-coder:3b'
PROMPT = 'Give four short numbered steps for checking a Python unit test failure. One brief sentence per step.'


def api(port, endpoint, payload=None, timeout=60):
    req = urllib.request.Request(f'http://127.0.0.1:{port}/{endpoint}',
                                 data=json.dumps(payload).encode() if payload is not None else None,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.load(response)


def temperature():
    for zone in Path('/sys/class/thermal').glob('thermal_zone*'):
        try:
            if (zone/'type').read_text().strip() == 'x86_pkg_temp':
                return int((zone/'temp').read_text())/1000
        except OSError:
            pass
    return None


def sample(port, label):
    initial = temperature()
    if initial is not None and initial >= 75:
        raise RuntimeError('Package temperature is too high to begin the bounded comparison')
    start = time.monotonic()
    result = api(port,'api/chat',{'model': MODEL, 'stream':False, 'keep_alive':'30s',
                 'options':{'num_ctx':4096,'num_predict':64,'temperature':0,'seed':7,'num_thread':4},
                 'messages':[{'role':'user','content':PROMPT}]})
    info = api(port,'api/ps')
    model = next((m for m in info.get('models',[]) if m.get('name')==MODEL),{})
    duration = result.get('eval_duration',0)
    return {'backend': label, 'seconds':round(time.monotonic()-start,2), 'output_tokens':result.get('eval_count'),
            'tokens_per_second':round(result['eval_count']/(duration/1e9),2) if duration else None,
            'load_seconds':round(result.get('load_duration',0)/1e9,2), 'model_bytes':model.get('size'),
            'vram_bytes':model.get('size_vram'), 'package_start_c':initial, 'package_end_c':temperature(),
            'response':result['message']['content'][:400]}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--vulkan',required=True,type=Path);p.add_argument('--port',type=int,default=11435);a=p.parse_args()
    os.umask(0o077);log_dir=Path(tempfile.mkdtemp(prefix='ollama-vulkan-bench-'));print(f'Private benchmark artifacts: {log_dir}',flush=True)
    if api(11434,'api/ps').get('models'):
        raise RuntimeError('Existing local model is loaded; wait for it to become idle before comparison')
    # A single normal-size local request provides a reference, without changing CPU controls.
    cpu=sample(11434,'existing CPU');print(json.dumps(cpu),flush=True)
    api(11434,'api/generate',{'model':MODEL,'keep_alive':0})
    env={**os.environ,'OLLAMA_HOST':f'127.0.0.1:{a.port}','OLLAMA_MODELS':str(Path.home()/'.ollama/models'),
         'OLLAMA_NO_CLOUD':'1','OLLAMA_VULKAN':'1','GGML_VK_VISIBLE_DEVICES':'0','OLLAMA_MAX_LOADED_MODELS':'1',
         'OLLAMA_NUM_PARALLEL':'1','OLLAMA_CONTEXT_LENGTH':'4096',
         'VK_DRIVER_FILES':'/run/opengl-driver/share/vulkan/icd.d/nouveau_icd.x86_64.json'}
    with (log_dir/'server.log').open('w') as log:
        proc=subprocess.Popen([str(a.vulkan),'serve'],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(40):
                if proc.poll() is not None: raise RuntimeError('Vulkan server exited')
                try:api(a.port,'api/version',timeout=1);break
                except OSError:time.sleep(.25)
            else: raise RuntimeError('Vulkan server did not become ready')
            if MODEL not in [m.get('name') for m in api(a.port,'api/tags').get('models',[])]:raise RuntimeError('Existing local model not available')
            gpu=sample(a.port,'Vulkan NVK'); print(json.dumps(gpu),flush=True)
            (log_dir/'report.json').write_text(json.dumps([cpu,gpu],indent=2)+'\n')
            api(a.port,'api/generate',{'model':MODEL,'keep_alive':0})
        finally:
            proc.terminate()
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    return 0

if __name__=='__main__':raise SystemExit(main())

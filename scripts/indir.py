"""Model ve isteğe bağlı eğitim verisini özgün kaynağından indirir."""
import argparse
import json
from pathlib import Path
from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--veri', action='store_true', help='MercanAI eğitim verisini indir')
args = parser.parse_args()
if args.veri:
    manifest = json.loads((ROOT/'data/mercanai_manifest.json').read_text(encoding='utf-8'))
    snapshot_download(repo_id=manifest['repository'], repo_type='dataset',
        revision=manifest['revision'], local_dir=ROOT.parent/'MercanAI-Turkce-SFT-QA-3.7M')
else:
    snapshot_download(repo_id='unsloth/Qwen3-8B-bnb-4bit', local_dir=ROOT/'modeller/Qwen3-8B-bnb-4bit')
    snapshot_download(repo_id='intfloat/multilingual-e5-small',
        revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',local_dir=ROOT/'modeller/multilingual-e5-small')

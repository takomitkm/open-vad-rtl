#!/usr/bin/env python3
"""Phase 6 ablation on DEV split: energy-only vs +ZCR gate vs +modulation gate vs both."""
from __future__ import annotations
import json, sys
from pathlib import Path
import numpy as np
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from run_benchmark import STAGING, metrics
from run_candidates import features_signbit

def predict(e, zcr, onset, offset, zcr_max, mod_shift, use_zcr, use_mod, ema_shift=6):
    state=0; oc=0; qc=0; zema=None; eema=None
    out=np.zeros(len(e),dtype=np.uint8)
    for i in range(len(e)):
        ev=int(e[i]); zv=int(zcr[i])
        if zema is None: zema=zv<<8; eema=ev<<8
        else:
            zema += ((zv<<8)-zema)>>ema_shift
            eema += ((ev<<8)-eema)>>ema_shift
        eema_i = eema>>8
        steady = abs(ev-eema_i) <= (eema_i>>mod_shift)
        zc = (zema > (zcr_max<<8)) if use_zcr else False
        music_like = zc and steady if use_mod else zc
        if state==0:
            if ev>=onset and not music_like:
                if oc==2: oc=0; qc=0; state=1
                else: oc+=1
            else: oc=0
        else:
            if ev<offset or music_like:
                if qc==4: oc=0; qc=0; state=0
                else: qc+=1
            else: qc=0
        out[i]=state
    return out

def main():
    entries=[json.loads(l) for l in (STAGING/'manifest.jsonl').read_text().splitlines()]
    dev=[e for e in entries if e['split']=='dev']
    feats={e['id']: features_signbit(np.load(STAGING/e['file'])) for e in dev}
    gts={e['id']: np.frombuffer((STAGING/(e['file']+'.gt.npy')).read_bytes(),dtype=np.uint8) for e in dev}
    configs=[
        ('energy-only', 255, 3, False, False),
        ('+zcr-gate', 122, 3, True, False),
        ('+mod-gate', 255, 3, False, True),
        ('+zcr+mod (frozen)', 122, 3, True, True),
    ]
    for name, zmax, msh, uz, um in configs:
        out={}
        for group in ('clean','music-only','mixed'):
            f1s=[];fprs=[];fphs=[]
            for e in dev:
                c=e['condition']
                if group=='mixed' and not c.startswith('music'): continue
                if group!='mixed' and c!=group: continue
                p=predict(*feats[e['id']],1_000_000,250_000,zmax,msh,uz,um)
                m=metrics(p,gts[e['id']])
                f1s.append(m['f1']);fprs.append(m['fpr']);fphs.append(m['false_alarms_per_hour'])
            out[group]=(float(np.mean(f1s)),float(np.mean(fprs)),float(np.mean(fphs)))
        print(f"{name:20s} cleanF1={out['clean'][0]:.4f} musicFPR={out['music-only'][1]:.4f} musicFA/h={out['music-only'][2]:.0f} mixedF1={out['mixed'][0]:.4f}")
    return 0
if __name__=='__main__':
    sys.exit(main())

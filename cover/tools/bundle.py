"""Bundle HTML without Internet. Reuse embedded weights unless --refresh-model."""
from pathlib import Path
import sys,json
BASE=Path(__file__).resolve().parents[1]
src=BASE/'src'
if '--refresh-model' in sys.argv:
    import numpy as np
    sys.path.insert(0,str(BASE.parent))
    from quilt import surface,person,LAYOUTS
    from detector import infer
    with np.load(BASE.parent/'results/model_6.npz') as z:
        p=person(np.random.default_rng(0))
        g=surface(p,np.arange(4),np.zeros(4),np.zeros((4,2,3,4)),np.zeros((4,9)),'base')
        model={k:z[k].tolist() for k in ('mean','sd','weights')}
        model['templates']=g[:,LAYOUTS[6]].reshape(4,18).tolist()
        model['expected']=infer(g,z)[0].tolist()
    (src/'model.json').write_text(json.dumps(model,separators=(',',':')),encoding='utf8')
packed=(src/'model.json').read_text(encoding='utf8')
page=(src/'desk.html').read_text(encoding='utf8')
for name,body in [('MODEL','const MODEL='+packed+';')]+[(f,(src/(f+'.js')).read_text(encoding='utf8')) for f in ('core','rig','ui')]:
    assert '/*'+name+'*/' in page
    page=page.replace('/*'+name+'*/',body)
(BASE/'experiment.html').write_text(page,encoding='utf8')

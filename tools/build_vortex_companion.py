"""Package only our companion, never the community game extension or runtimes.

With --payload-package the matching MCD2 Graphics Vortex package (our own
files plus its contract) is bundled, so installing this one extension is
enough: the companion installs the package and fetches the pinned
requirements itself. Frameworks and vendor runtimes are never bundled.
"""
import argparse
import json
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]
FORBIDDEN=('reshade64.dll','d3d12.asi','nvngx_','sl.','amd_fidelityfx_','dlss-enabler','version.dll','renodx','xgameruntime')
def check_payload_package(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if 'mcd2-install.json' not in names:raise ValueError('Payload package has no install contract')
        contract=json.loads(z.read('mcd2-install.json'))
        if contract.get('kind')!='mcd2-graphics':raise ValueError('Not an MCD2 Graphics package')
        for name in names:
            base=name.rsplit('/',1)[-1].lower()
            if name not in ('mcd2-install.json','LICENSE.txt') and not name.startswith('payload/'):raise ValueError('Unexpected package member: '+name)
            if any(base.startswith(p) for p in FORBIDDEN):raise ValueError('Third-party runtime in package: '+name)
        return contract['packageVersion']
def build(output,payload_package=None):
    output=Path(output)
    if output.exists():raise ValueError('Output already exists')
    source=ROOT/'integrations/vortex'
    members=[source/'index.js',source/'info.json',*sorted((source/'src').glob('*.js'))]
    if payload_package is not None:check_payload_package(payload_package)
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT/'LICENSE','LICENSE.txt')
        for member in members:z.write(member,member.relative_to(source).as_posix())
        if payload_package is not None:z.write(payload_package,'package/MCD2-Graphics-Vortex.zip')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--payload-package',type=Path,help='Matching MCD2-Graphics-Vortex.zip to bundle for one-click setup')
    a=p.parse_args();build(a.output,a.payload_package)

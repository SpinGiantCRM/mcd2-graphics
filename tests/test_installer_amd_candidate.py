"""Candidate assembly is offline, pinned, diagnostic-free and reversible."""
import hashlib
import subprocess
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('assembler',ROOT/'tools/assemble_amd_candidate.py')
assembler=importlib.util.module_from_spec(spec);spec.loader.exec_module(assembler)
sha=lambda b:hashlib.sha256(b).hexdigest()

class CandidateAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.out=self.root/'candidate';self.archive=self.root/'artifact.zip'
        self.source='a'*40;self.url='https://github.com/SpinGiantCRM/mcd2-graphics/actions/runs/1/artifacts/2'
        self.content={n:('own fixture '+n).encode() for n in assembler.OWN}
        self.content['experimental-reshade/ReShade64.dll']=b'framework fixture'
        self.content['probe/fg-chain-observer.addon64']=b'diagnostic fixture'
        self.content['isolated-fsr-probe/fsr-owned-inputs.exe']=b'probe fixture'
        self.content['sr/build-receipt.json']=json.dumps({'fsrBridgeSHA256':sha(self.content['isolated-fsr-game-bridge/mcd2-fsr-game-bridge.dll'])}).encode()
        self.content['ui/build-receipt.json']=json.dumps({'version':'0.3.0-preview.1','payloadSHA256':{Path(n).name:sha(b) for n,b in self.content.items() if n.startswith('ui/Pak/')}}).encode()
        self.baseline={'version':'0.3.0-preview.1','files':{'Dungeons/Binaries/Win64/old.addon64':'c'*64},'upgradeFrom':{}}
        self.lock={'game':{'exeSHA256':'e'*64,'steamBuildID':'1'},'dependencies':{'ReShade':{'file':assembler.BIN+'d3d12.asi','sha256':'f'*64,'download':'old','archiveSHA256':'f'*64,'archiveMembers':{},'buildReceiptSHA256':'f'*64},'DLSSRuntime':{'file':assembler.BIN+'MCD2Graphics/ngx-runtime/nvngx_dlss.dll','sha256':'b'*64}}}
        (self.root/'manifest.json').write_text(json.dumps(self.baseline));(self.root/'dependencies.lock.json').write_text(json.dumps(self.lock))
        for name in ('third-party/FSR-SDK-HEADERS-LICENSE.txt','third-party/AntiLag2/LICENSE.txt'):
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('Fixture license')
    def write(self, mutate=None, extra=None):
        pins={n:sha(b) for n,b in self.content.items()}
        r={'sourceCommit':self.source,'files':pins}
        if mutate:mutate(r)
        with zipfile.ZipFile(self.archive,'w') as z:
            for n,b in self.content.items():z.writestr(n,b)
            z.writestr('windows-build-receipt.json',json.dumps(r))
            if extra:z.writestr(*extra)
        return sha(self.archive.read_bytes())
    def build(self, pin=None, source=None, version='0.4.0-amd.dev.1', url=None):
        if pin is None:pin=self.write()
        with patch.object(assembler,'ROOT',self.root):
            return assembler.assemble(self.archive,pin,source or self.source,self.out,version,url or self.url)
    def test_exact_mapping_external_dependencies_and_release_preservation(self):
        before={n:(self.root/n).read_bytes() for n in ['manifest.json','dependencies.lock.json']}
        r=self.build();m=json.loads((self.out/'manifest.json').read_text());lock=json.loads((self.out/'dependencies.lock.json').read_text())
        self.assertEqual(set(m['files']),set(assembler.OWN.values())|set(assembler.CONFIG))
        for n,pin in m['files'].items():self.assertEqual(sha((self.out/'payload'/n).read_bytes()),pin)
        self.assertFalse(r['windowsRuntimeQualified']);self.assertFalse(r['frameworkBundled']);self.assertTrue(m['candidateOnly'])
        self.assertEqual(m['uiMetadataVersion'],'0.3.0-preview.1')
        prior=m['upgradeFrom'][self.baseline['version']]
        self.assertEqual(prior[self.lock['dependencies']['DLSSRuntime']['file']],'b'*64)
        self.assertEqual(lock['dependencies']['ReShade']['file'],assembler.BIN+'d3d12.asi')
        self.assertEqual(lock['game'],assembler.GAME)
        self.assertNotIn('download',lock['dependencies']['ReShade']);self.assertNotIn('archiveSHA256',lock['dependencies']['ReShade'])
        self.assertEqual(lock['dependencies']['ReShade']['upgradeFromFiles'],{assembler.BIN+'d3d12.asi':'f'*64})
        self.assertIn('Fixture license',(self.out/'AMD_BRIDGE_NOTICES.txt').read_text())
        for ident,(n,pin) in assembler.FSR_RUNTIME.items():self.assertEqual(lock['dependencies'][ident]['sha256'],pin)
        self.assertFalse(any(p.name.startswith(('amd_fidelityfx_','nvngx_','sl.')) or p.name in ['ReShade64.dll','fg-chain-observer.addon64'] or p.suffix=='.exe' for p in (self.out/'payload').rglob('*')))
        for n,b in before.items():self.assertEqual((self.root/n).read_bytes(),b)
    def integration_inputs(self):
        addon='gdk-save-bridge/mcd2-gdk-save-bridge.addon64'
        self.content[addon]=b'own GDK transport fixture'
        self.content['gdk-save-bridge/build-result.json']=json.dumps({
            'runtimeQualified':False,'sourceSHA256':{'src/gdk/save_bridge_addon.cpp':'a'*64},
            'files':{Path(addon).name:sha(self.content[addon])}}).encode()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.1'
        self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        self.lock['game']['winGDK']={'version':'fixture','exeSHA256':'1'*64}
        (self.root/'dependencies.lock.json').write_text(json.dumps(self.lock))
        upgrade=self.root/'qualification/providers/dev25-upgrade-files.json'
        upgrade.parent.mkdir(parents=True)
        upgrade.write_text(json.dumps({'version':'0.4.0-amd.dev.25','files':{
            assembler.BIN+'released.addon64':'2'*64,assembler.BIN+'MCD2Graphics/ngx-runtime/nvngx_dlss.dll':'3'*64}}))
    def test_integration_delivers_bridge_provenance_edition_identity_and_dev25_upgrade(self):
        self.integration_inputs()
        r=self.build(version='0.5.0-integration.dev.1')
        m=json.loads((self.out/'manifest.json').read_text())
        lock=json.loads((self.out/'dependencies.lock.json').read_text())
        self.assertEqual(lock['game']['winGDK'],self.lock['game']['winGDK'])
        self.assertEqual(m['files'][assembler.BIN+'mcd2-gdk-save-bridge.addon64'],sha(b'own GDK transport fixture'))
        self.assertIn('0.4.0-amd.dev.25',m['upgradeFrom'])
        self.assertEqual(m['upgradeFrom']['0.4.0-amd.dev.25'][assembler.BIN+'released.addon64'],'2'*64)
        self.assertIn('gdk-save-bridge/build-result.json',r['sourceBuildReceipts'])
        self.assertTrue((self.out/'provenance/gdk-save-bridge/build-result.json').is_file())
        self.assertFalse((self.out/'payload'/assembler.BIN/'xgameruntime.thunks.dll').exists())
    def complete_mfg_inputs(self):
        self.integration_inputs()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.2';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        self.content['mfg-game-bridge/mcd2-mfg-game-bridge.dll']=b'own MFG fixture'
        self.content['mfg-game-bridge/build-receipt.json']=json.dumps({'schemaVersion':1,'kind':'mfg-game-bridge','abi':'Microsoft C++ x64','runtimeBundled':False,'binarySHA256':{'mcd2-mfg-game-bridge.dll':sha(b'own MFG fixture')}}).encode()
        p=self.root/'third-party/NVIDIA-SDK-LICENSE.txt';p.write_text('Fixture declaration license')
    def test_complete_mfg_package_requires_own_bridge_and_external_pinned_runtime(self):
        self.complete_mfg_inputs();r=self.build(version='0.5.0-integration.dev.2')
        m=json.loads((self.out/'manifest.json').read_text());lock=json.loads((self.out/'dependencies.lock.json').read_text())
        self.assertEqual(m['files'][assembler.BIN+'mcd2-mfg-game-bridge.dll'],sha(b'own MFG fixture'))
        self.assertEqual(lock['game']['winGDK']['version'],'1.1.3.0')
        self.assertEqual(lock['game']['winGDK']['exeSHA256'],'22581b59ebf5675f706b5f27657d12b5de4c433908363800c7ac391ff586142e')
        runtime=lock['dependencies']['MfgSoftwareRuntime']
        self.assertEqual(runtime['archiveMembers'][assembler.BIN+'MCD2Graphics/mfg/dlss-enabler-headless.dll'],'version.dll')
        self.assertEqual(runtime['sha256'],'f131734e9bf1fd191a9f60fad54231cd88e45ada3c957bd02c8763f8e9ad4440')
        self.assertFalse((self.out/'payload'/runtime['file']).exists())
    def test_dev5_upgrades_dev4_installs_and_points_at_the_artifact_framework(self):
        self.complete_mfg_inputs()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.5';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        p=self.root/'qualification/providers/dev4-upgrade-files.json'
        p.write_bytes((ROOT/'qualification/providers/dev4-upgrade-files.json').read_bytes())
        self.build(version='0.5.0-integration.dev.5')
        prior=json.loads((self.out/'manifest.json').read_text())['upgradeFrom']
        lock=json.loads((self.out/'dependencies.lock.json').read_text())
        for name in ('0.5.0-integration.dev.4','0.5.0-integration.dev.4-install.1'):
            self.assertEqual(prior[name],json.loads(p.read_text())['files'])
        self.assertEqual(lock['dependencies']['ReShade']['acquisition'],{'method':'browser','url':self.url})
    def test_hosted_framework_copy_is_downloaded_directly_at_a_fixed_commit(self):
        pin=sha(b'framework fixture');path=f'qualification/fg-release/dependencies/framework/{pin}/ReShade64.dll'
        self.complete_mfg_inputs()
        hosted=self.root/'qualification/providers/framework-downloads.json';hosted.parent.mkdir(parents=True,exist_ok=True)
        hosted.write_text(json.dumps({'schemaVersion':1,'frameworks':{pin:{'commit':'b'*40,'path':path}}}))
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.5';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        d4=self.root/'qualification/providers/dev4-upgrade-files.json';d4.write_bytes((ROOT/'qualification/providers/dev4-upgrade-files.json').read_bytes())
        self.build(version='0.5.0-integration.dev.5')
        reshade=json.loads((self.out/'dependencies.lock.json').read_text())['dependencies']['ReShade']
        self.assertEqual(reshade['acquisition'],{'method':'direct','url':'https://raw.githubusercontent.com/SpinGiantCRM/mcd2-graphics/'+'b'*40+'/'+path})
        hosted.write_text(json.dumps({'schemaVersion':1,'frameworks':{pin:{'commit':'main','path':path}}}))
        import shutil;shutil.rmtree(self.out)
        with self.assertRaisesRegex(ValueError,'hosted framework'):self.build(version='0.5.0-integration.dev.5')
        real=json.loads((ROOT/'qualification/providers/framework-downloads.json').read_text())['frameworks']
        for digest,entry in real.items():
            self.assertEqual(sha((ROOT/entry['path']).read_bytes()),digest)
    def test_same_source_framework_rebuild_keeps_the_committed_tested_copy(self):
        self.complete_mfg_inputs()
        receipt={'commit':'c'*40,'patchSHA256':'d'*64,'additionalPatchSHA256':{'x':'e'*64},'configuration':'Release x64 full addon support'}
        self.content['experimental-reshade/build-receipt.json']=json.dumps(receipt).encode()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.5';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        d4=self.root/'qualification/providers/dev4-upgrade-files.json';d4.write_bytes((ROOT/'qualification/providers/dev4-upgrade-files.json').read_bytes())
        tested='f'*64;folder=self.root/f'qualification/fg-release/dependencies/framework/{tested}';folder.mkdir(parents=True)
        (folder/'build-receipt.json').write_text(json.dumps(receipt))
        path=f'qualification/fg-release/dependencies/framework/{tested}/ReShade64.dll'
        (self.root/'qualification/providers/framework-downloads.json').write_text(json.dumps({'schemaVersion':1,'frameworks':{tested:{'commit':'b'*40,'path':path}}}))
        self.build(version='0.5.0-integration.dev.5')
        reshade=json.loads((self.out/'dependencies.lock.json').read_text())['dependencies']['ReShade']
        self.assertEqual(reshade['sha256'],tested)
        self.assertEqual(reshade['acquisition']['method'],'direct')
        changed=dict(receipt,patchSHA256='0'*64);self.content['experimental-reshade/build-receipt.json']=json.dumps(changed).encode()
        import shutil;shutil.rmtree(self.out);self.build(version='0.5.0-integration.dev.5')
        reshade=json.loads((self.out/'dependencies.lock.json').read_text())['dependencies']['ReShade']
        self.assertEqual(reshade['sha256'],sha(b'framework fixture'));self.assertEqual(reshade['acquisition']['method'],'browser')
    def test_dev5_native_rebuild_upgrades_dev5_and_dev4_installs(self):
        self.complete_mfg_inputs()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.5';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        for name in ('dev4-upgrade-files.json','dev5-upgrade-files.json'):
            p=self.root/'qualification/providers'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/'qualification/providers'/name).read_bytes())
        self.build(version='0.5.0-integration.dev.5-native.1')
        self.assertEqual(json.loads((self.out/'manifest.json').read_text())['uiMetadataVersion'],'0.5.0-integration.dev.5')
        prior=json.loads((self.out/'manifest.json').read_text())['upgradeFrom']
        dev5=json.loads((ROOT/'qualification/providers/dev5-upgrade-files.json').read_text())
        for name in dev5['versions']:self.assertEqual(prior[name],dev5['files'])
        self.assertIn('0.5.0-integration.dev.4',prior)
        reshade=json.loads((self.out/'dependencies.lock.json').read_text())['dependencies']['ReShade']
        self.assertIn({assembler.BIN+'d3d12.asi':dev5['framework']},reshade['upgradeFromFileSets'])
        merged=assembler.integration_dependency_lock(json.loads((self.out/'dependencies.lock.json').read_text()),json.loads((ROOT/'qualification/providers/steam-26808837/dependencies-win-x64-2026-12-03.lock.json').read_text()))
        self.assertIn({assembler.BIN+'d3d12.asi':dev5['framework']},merged['dependencies']['ReShade']['upgradeFromFileSets'])
    def test_native2_upgrades_native1_dev5_and_their_frameworks(self):
        self.complete_mfg_inputs()
        ui=json.loads(self.content['ui/build-receipt.json']);ui['version']='0.5.0-integration.dev.5';self.content['ui/build-receipt.json']=json.dumps(ui).encode()
        for name in ('dev4-upgrade-files.json','dev5-upgrade-files.json','dev5-native1-upgrade-files.json'):
            p=self.root/'qualification/providers'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((ROOT/'qualification/providers'/name).read_bytes())
        self.build(version='0.5.0-integration.dev.5-native.2')
        prior=json.loads((self.out/'manifest.json').read_text())['upgradeFrom']
        native1=json.loads((ROOT/'qualification/providers/dev5-native1-upgrade-files.json').read_text())
        for name in native1['versions']:self.assertEqual(prior[name],native1['files'])
        self.assertIn('0.5.0-integration.dev.5-install.1',prior)
        sets=json.loads((self.out/'dependencies.lock.json').read_text())['dependencies']['ReShade']['upgradeFromFileSets']
        self.assertIn({assembler.BIN+'d3d12.asi':native1['framework']},sets)
    def test_selected_integration_locks_admit_earlier_frameworks_and_only_tested_loader(self):
        pin=json.loads((ROOT/'qualification/providers/windows-candidate-integration.json').read_text())
        key=assembler.BIN+'d3d12.asi'
        for selected in pin['installerDependencyLocks'].values():
            data=(ROOT/selected['path']).read_bytes();self.assertEqual(sha(data),selected['sha256'])
            released=json.loads(data);self.assertEqual(released['game'],assembler.GAME)
            loader=released['dependencies']['BlueprintLoader']
            self.assertEqual((loader['version'],loader['minimumVersion']),('2.8','2.8'));self.assertNotIn('compatibleReleases',loader)
            attribute=subprocess.check_output(['git','check-attr','text','--',selected['path']],cwd=ROOT,text=True)
            self.assertTrue(attribute.strip().endswith(': unset'))
            result=assembler.integration_dependency_lock({'game':assembler.GAME,'dependencies':{'ReShade':{'sha256':'9'*64}}},released)
            accepted=[x[key] for x in result['dependencies']['ReShade']['upgradeFromFileSets']]
            for earlier in ('aceaf1aabbf1138f3b326baf9b938c9652b13779446be5e58c7fbe3f29dcd3e7','9fdac099b390ff2d88d4cf6d51685f9991ea7484e6a70fe0b092019d7adddba2'):self.assertIn(earlier,accepted)
    def test_complete_mfg_package_refuses_missing_bridge_before_output(self):
        self.complete_mfg_inputs();del self.content['mfg-game-bridge/mcd2-mfg-game-bridge.dll']
        with self.assertRaisesRegex(ValueError,'MFG'):self.build(version='0.5.0-integration.dev.2')
        self.assertFalse(self.out.exists())
    def test_complete_mfg_package_refuses_wrong_bridge_receipt(self):
        self.complete_mfg_inputs();self.content['mfg-game-bridge/build-receipt.json']=json.dumps({'binarySHA256':{'mcd2-mfg-game-bridge.dll':'0'*64}}).encode()
        with self.assertRaisesRegex(ValueError,'MFG'):self.build(version='0.5.0-integration.dev.2')
        self.assertFalse(self.out.exists())
    def test_integration_refuses_missing_or_mismatched_gdk_receipt_before_output(self):
        self.integration_inputs()
        self.content['gdk-save-bridge/build-result.json']=json.dumps({'files':{'mcd2-gdk-save-bridge.addon64':'0'*64}}).encode()
        with self.assertRaisesRegex(ValueError,'GDK'):
            self.build(version='0.5.0-integration.dev.1')
        self.assertFalse(self.out.exists())
    def test_integration_platform_locks_preserve_released_runtimes_and_new_binding(self):
        assembled={'game':{'steamBuildID':'new','winGDK':{'exeSHA256':'1'*64}},
                   'dependencies':{'ReShade':{'sha256':'2'*64},'Streamline':{'version':'old'}},
                   'editionDependencies':{'WinGDK':{'GDKRuntime':{'sha256':'3'*64}}}}
        released={'game':{'steamBuildID':'old'},'dependencies':{
            'ReShade':{'file':assembler.BIN+'d3d12.asi','sha256':'4'*64},'Streamline':{'version':'2.14.16'},'BlueprintLoader':{'version':'2.7'}}}
        result=assembler.integration_dependency_lock(assembled,released)
        self.assertEqual(result['game'],assembled['game'])
        self.assertEqual(result['dependencies']['ReShade']['sha256'],assembled['dependencies']['ReShade']['sha256'])
        self.assertIn({assembler.BIN+'d3d12.asi':'4'*64},result['dependencies']['ReShade']['upgradeFromFileSets'])
        self.assertEqual(result['dependencies']['Streamline'],released['dependencies']['Streamline'])
        self.assertEqual(result['dependencies']['BlueprintLoader'],released['dependencies']['BlueprintLoader'])
        self.assertEqual(result['editionDependencies'],assembled['editionDependencies'])
        assembled['dependencies']['MfgSoftwareRuntime']={'file':'external.dll','sha256':'5'*64}
        self.assertEqual(assembler.integration_dependency_lock(assembled,released)['dependencies']['MfgSoftwareRuntime'],assembled['dependencies']['MfgSoftwareRuntime'])
    def test_workflow_uses_a_bounded_selectable_current_receipt(self):
        workflow=(ROOT/'.github/workflows/amd-installer-candidate.yml').read_text()
        self.assertIn('qualification_receipt:',workflow)
        self.assertIn('qualification/providers/windows-candidate-integration.json',workflow)
        self.assertIn("qualification/providers/windows-candidate-*.json",workflow)
        self.assertIn('re.fullmatch(',workflow)
        self.assertNotIn('windows-candidate-pr52-2026-10-12.json',workflow)
        self.assertIn("p.get('selectionNeedsRebuild',False)",workflow)
        self.assertIn("p.get('sourceChangedAfterSelection',False)",workflow)
        self.assertEqual(workflow.count("if: steps.candidate.outputs.ready == 'true'"),3)
        pin=json.loads((ROOT/'qualification/providers/windows-candidate-current.json').read_text())
        self.assertRegex(pin['archiveSHA256'],r'^[0-9a-f]{64}$')
        self.assertRegex(pin['sourceCommit'],r'^[0-9a-f]{40}$')
        self.assertGreater(pin['artifact'],0)
        self.assertGreater(pin['run'],0)
        self.assertIn('probe/FG_SCENE_COPY.cso',pin['receipt']['files'])
        # Build receipts stay historical. Later runtime acceptance must point
        # to evidence for the exact selected native artifact and candidate.
        self.assertFalse(pin['receipt']['runtimeQualified'])
        for flag,field in [('windowsRadeonRuntimeQualified','windowsAcceptance'),
                           ('linuxFullArtifactRuntimeQualified','linuxAcceptance')]:
            if pin.get(flag,False):
                acceptance=json.loads((ROOT/pin[field]).read_text())
                self.assertEqual(acceptance['candidate'],pin['candidateVersion'])
                self.assertTrue(acceptance['overall'].startswith('PASS WITH KNOWN ISSUES'))
                self.assertEqual(acceptance['remainingRequiredWorkForThisAcceptance'],[])
        linux=json.loads((ROOT/pin['linuxAcceptance']).read_text())
        self.assertEqual(linux['inputs']['artifact'],pin['artifact'])
        self.assertEqual(linux['inputs']['nativeSourceCommit'],pin['sourceCommit'])

    def test_workflow_uses_selected_platform_dependency_locks(self):
        import copy,hashlib,textwrap
        workflow=(ROOT/'.github/workflows/amd-installer-candidate.yml').read_text()
        body=workflow.split("          locks=p.get('installerDependencyLocks')",1)[1]
        body=body.split("          with open(os.environ['GITHUB_OUTPUT']",1)[0]
        code="locks=p.get('installerDependencyLocks')\n"+textwrap.dedent(body)
        stage=self.root/'workflow';(stage/'inputs').mkdir(parents=True)
        (stage/'inputs/dependencies.lock.json').write_text('{}')
        pin=json.loads((ROOT/'qualification/providers/windows-candidate-current.json').read_text())
        def execute(selected):
            original=Path.cwd()
            try:
                import os
                os.chdir(ROOT)
                exec(code,{'p':selected,'stage':stage,'pathlib':__import__('pathlib'),'sys':__import__('sys'),
                           'hashlib':hashlib,'json':json,'re':__import__('re')})
            finally:os.chdir(original)
        execute(pin)
        for rid,lock in pin['installerDependencyLocks'].items():
            self.assertEqual((stage/f'{rid}-dependencies.lock.json').read_bytes(),(ROOT/lock['path']).read_bytes())
            import subprocess
            attribute=subprocess.check_output(['git','check-attr','text','--',lock['path']],cwd=ROOT,text=True)
            self.assertTrue(attribute.strip().endswith(': unset'),'Pinned dependency bytes must survive Windows checkout')
        for invalid in ('path','sha256','missing'):
            selected=copy.deepcopy(pin)
            if invalid=='missing':del selected['installerDependencyLocks']['linux-x64']
            else:selected['installerDependencyLocks']['linux-x64'][invalid]='../untrusted.json' if invalid=='path' else '0'*64
            with self.assertRaises((ValueError,KeyError)):execute(selected)
        historical=copy.deepcopy(pin);del historical['installerDependencyLocks']
        execute(historical)
        self.assertEqual((stage/'linux-x64-dependencies.lock.json').read_text(),'{}')

    def test_archive_and_source_mismatch_before_output(self):
        pin=self.write()
        for kwargs in [{'pin':'0'*64},{'pin':pin,'source':'0'*40}]:
            with self.assertRaises(ValueError):self.build(**kwargs)
            self.assertFalse(self.out.exists())
    def test_member_pin_mismatch(self):
        pin=self.write(lambda r:r['files'].update({'sr/live_dense.cso':'0'*64}))
        with self.assertRaisesRegex(ValueError,'member hash'):self.build(pin=pin)
        self.assertFalse(self.out.exists())
    def test_unrecorded_and_unsafe_member_refused(self):
        for n in ['extra.dll','../escape.dll','C:/escape.dll','escape\\file.dll']:
            with self.subTest(n=n):
                pin=self.write(extra=(n,b'unknown'))
                with self.assertRaises(ValueError):self.build(pin=pin)
                self.assertFalse(self.out.exists())
    def test_duplicate_member_refused(self):
        pin=self.write(extra=('sr/live_dense.cso',b'duplicate'))
        with self.assertRaisesRegex(ValueError,'Duplicate'):self.build(pin=pin)
        self.assertFalse(self.out.exists())
    def test_wrong_bridge_binding(self):
        self.content['sr/build-receipt.json']=b'{"fsrBridgeSHA256":"bad"}'
        with self.assertRaisesRegex(ValueError,'binding'):self.build()
        self.assertFalse(self.out.exists())
    def test_missing_license_prevents_output(self):
        (self.root/'third-party/AntiLag2/LICENSE.txt').unlink()
        with self.assertRaises(FileNotFoundError):self.build()
        self.assertFalse(self.out.exists())
    def test_ui_mismatch(self):
        self.content['ui/build-receipt.json']=b'{"version":"old","payloadSHA256":{"MCD2Graphics_P.pak":"bad"}}'
        with self.assertRaisesRegex(ValueError,'UI payload'):self.build()
    def test_output_release_version_and_signed_url_refused(self):
        with self.assertRaises(ValueError):self.build(version='0.3.0-preview.1')
        with self.assertRaises(ValueError):self.build(url=self.url+'?sig=secret')
        self.out.mkdir();(self.out/'keep.txt').write_text('keep')
        with self.assertRaises(ValueError):self.build()
        self.assertEqual((self.out/'keep.txt').read_text(),'keep')

if __name__=='__main__':unittest.main()

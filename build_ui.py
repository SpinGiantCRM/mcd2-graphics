"""Compile UI into an isolated directory; never install into a game directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
UI_SOURCES = ('ModActor.cs', 'ProviderSaveWords.cs', 'ProviderMenuClient.cs',
              'ProviderRuntimeWords.cs', 'ProviderRuntimeClient.cs', 'AdvancedSettings.cs', 'AdvancedInfoWidget.cs', 'AdvancedSettingsPanel.cs', 'NativeSettingsWidgets.cs', 'RuntimeDiagnostics.cs', 'RuntimeDiagnosticsOverlay.cs', 'UpscalingSharpness.cs')
LABEL_FIX_SOURCES = ('tools/NeoRuneLabelFix/NeoRuneLabelFix.csproj', 'tools/NeoRuneLabelFix/Program.cs')
SOURCE_INPUTS = tuple('src/ui/' + name for name in UI_SOURCES) + (
    'src/ui/mod-info.json', 'build_ui.py', *LABEL_FIX_SOURCES, 'dependencies.lock.json', 'manifest.json')
PAYLOAD_NAMES = tuple('MCD2Graphics_P.' + ext for ext in ('pak', 'ucas', 'utoc'))

# Game 1.2.2 removed MinimapHelpersLibrary. NeoRune 1.0.0's font helpers call it
# unconditionally, which crashes the Blueprint VM. Use each helper's own existing
# fallback instead, and only in a build-local copy of the exact reviewed files.
FONT_HELPERS = {
    'Log.cs': ('df07756e87724414caf64e7ced239f7a763bb8afdd3119ef0aa27965cca31424', 'text.Font'),
    'Ui.cs': ('99be8e4bc217d120ea142abd9010e3ff16763311adea6b583baac29fb4785de5', 'label.Font'),
}
REMOVED_FONT_CALL = b'UMinimapHelpersLibrary.GetDefaultFont()'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_sha(path):
    # Match canonical Git text blobs even on a Windows CRLF checkout.
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def response_file(arguments):
    # NeoRune response files use one complete argument per line, not shell quoting.
    if any('\n' in value or '\r' in value for value in arguments):
        raise ValueError('UI compiler arguments must not contain line breaks')
    return '\n'.join(arguments) + '\n'


def compatible_helpers(helpers, directory):
    """Return helper paths, with the two removed-API calls replaced in copies."""
    result = []
    for path in helpers:
        data = path.read_bytes()
        if REMOVED_FONT_CALL not in data:
            result.append(path)
            continue
        pin, fallback = FONT_HELPERS.get(path.name, (None, None))
        if sha(path) != pin or data.count(REMOVED_FONT_CALL) != 1:
            raise ValueError('Unreviewed use of the removed game font API: ' + path.name)
        directory.mkdir(parents=True, exist_ok=True)
        copy = directory / path.name
        copy.write_bytes(data.replace(REMOVED_FONT_CALL, fallback.encode()))
        result.append(copy)
    return result


def repair_label(dotnet, sdk, pack_tools, output):
    """Keep NeoRune's label but stop its Build calling the removed font API.

    The compiler emits the label itself, so it cannot be fixed in source. The tool
    refuses anything but the one reviewed instruction, then the same pack commands
    the compiler used are repeated on the repaired staging tree.
    """
    tool = output / 'LabelFix'
    env = dict(os.environ, DOTNET_ROOT=str(dotnet.parent), EnableSourceControlManagerQueries='false')
    subprocess.run([str(dotnet), 'build', str(ROOT / LABEL_FIX_SOURCES[0]), '-c', 'Release', '-o', str(tool),
                    '-p:NeoRuneTools=' + str(sdk / 'tools'), '-p:BaseIntermediateOutputPath=' + str(output / 'LabelFixObj') + '/',
                    '--verbosity', 'quiet'], check=True, capture_output=True, text=True, env=env)
    staging = output / 'Temp/Staging'
    labels = list(staging.rglob('NeoRuneMark.uasset'))
    if len(labels) != 1:
        raise RuntimeError('Expected one generated NeoRune label')
    subprocess.run([str(dotnet), str(tool / 'NeoRuneLabelFix.dll'), str(labels[0])], check=True, capture_output=True, text=True, env=env)
    pak = output / 'Pak/MCD2Graphics_P'
    subprocess.run([str(pack_tools / 'retoc.exe'), 'to-zen', '--version', 'UE5_6', str(staging), str(pak) + '.utoc'], check=True)
    subprocess.run([str(pack_tools / 'repak.exe'), 'pack', '-q', '--version', 'V11', str(output / 'Temp/Header'), str(pak) + '.pak'], check=True)
    return sha(labels[0])


def build_ui(dotnet, sdk, pack_tools, output, *, actor=None, extra_sources=()):
    dotnet, sdk, pack_tools, output = (Path(p).resolve() for p in (dotnet, sdk, pack_tools, output))
    if output.exists() and any(output.iterdir()):
        raise ValueError('UI output directory must be empty')
    pins = json.loads((ROOT / 'dependencies.lock.json').read_text(encoding='utf-8'))['buildDependencies']
    nuspec = ET.parse(sdk / 'NeoRune.Sdk.nuspec').getroot()
    version = next(node.text for node in nuspec.iter() if node.tag.rsplit('}', 1)[-1] == 'version')
    if version != pins['NeoRuneSDK'] or version != pins['NeoRuneTool']:
        raise ValueError('NeoRune package differs from the build dependency pin')
    installed = subprocess.check_output([str(dotnet), '--version'], text=True).strip()
    if installed != pins['dotnetSDK']:
        raise ValueError('Expected .NET SDK ' + pins['dotnetSDK'])
    refs = dotnet.parent / 'packs/Microsoft.NETCore.App.Ref' / pins['dotnetReferencePack'] / 'ref/net10.0'
    if not refs.is_dir() or not list(refs.glob('*.dll')):
        raise ValueError('Missing pinned .NET reference pack')
    helpers = sorted((sdk / 'src').glob('*.cs'))
    if not helpers or not all((sdk / 'ref' / name).is_file() for name in ('NeoRune.Abstractions.dll', 'NeoRune.Game.dll')):
        raise ValueError('Incomplete NeoRune SDK')
    metadata = json.loads((ROOT / 'src/ui/mod-info.json').read_text(encoding='utf-8'))
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    # The root package still owns frozen preview files; candidate metadata has
    # its own version, pinned by this same consumed manifest in the UI receipt.
    version = manifest.get('uiCandidateVersion', manifest['version'])
    sources = [Path(actor).resolve() if actor else ROOT / 'src/ui/ModActor.cs']
    sources += [ROOT / 'src/ui' / name for name in UI_SOURCES[1:]]
    sources += [Path(path).resolve() for path in extra_sources]
    args = ['build', '--mod=MCD2Graphics', '--out=' + str(output), '--tools=' + str(pack_tools)]
    args += ['--title=' + metadata['title'], '--version=' + version,
             '--author=' + metadata['author'], '--author-url=' + metadata['authorURL'],
             '--description=' + metadata['description']]
    references = sorted(refs.glob('*.dll')) + [sdk / 'ref' / name for name in ('NeoRune.Abstractions.dll', 'NeoRune.Game.dll')]
    args += ['--ref=' + str(path) for path in references]
    output.mkdir(parents=True, exist_ok=True)
    compiled_helpers = compatible_helpers(helpers, output / 'CompatHelpers')
    args += ['--source=' + str(path) for path in compiled_helpers + sources]
    response = response_file(args)
    rsp = output / 'ui-build.rsp'
    rsp.write_text(response, encoding='utf-8')
    result = subprocess.run([str(dotnet), str(sdk / 'tools/neorune.dll'), '@' + str(rsp)], capture_output=True, text=True)
    (output / 'ui-build.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode or re.search(r'\berror\s+\w+\d+:', result.stdout + result.stderr, re.I):
        raise RuntimeError('NeoRune compilation failed; inspect ui-build.log')
    label = repair_label(dotnet, sdk, pack_tools, output)
    # SDK 1.0 creates versioned ModInfo and packs its discovery header. Rebuilding
    # ModInfo with the legacy builder here would discard generated mod settings.
    for name in ('ModInfo.uasset', 'ModInfo.uexp'):
        if not (output / 'Assets' / name).is_file():
            raise RuntimeError('Compiler did not produce ModInfo')
    for name in PAYLOAD_NAMES:
        if not (output / 'Pak' / name).is_file() or not (output / 'Pak' / name).stat().st_size:
            raise RuntimeError('Compiler did not produce the complete UI package')
    sdk_receipt = json.loads((output / 'Pak/MCD2Graphics_P.neorune.json').read_text(encoding='utf-8'))
    if sdk_receipt.get('neoRune') != pins['NeoRuneTool'] or sdk_receipt.get('version') != version or sdk_receipt.get('mod') != 'MCD2Graphics':
        raise RuntimeError('Compiler metadata receipt differs from the requested build')
    receipt = {
        'schemaVersion': 3, 'candidateOnly': True, 'version': version,
        'sourceFileSHA256': {name: source_sha(ROOT / name) for name in SOURCE_INPUTS},
        'payloadSHA256': {name: sha(output / 'Pak' / name) for name in PAYLOAD_NAMES},
        'metadataAPI': 'Blueprint Loader 2.0 BP_ModInfo; SDK-generated versioned metadata; no popup API',
        'compiler': 'NeoRune ' + pins['NeoRuneTool'] + ' / .NET reference pack ' + pins['dotnetReferencePack'],
        'toolSHA256': {'dotnet': sha(dotnet), **{path.name: sha(path) for path in sorted((sdk / 'tools').glob('*.dll'))}},
        'packToolSHA256': {name: sha(pack_tools / name) for name in ('repak.exe', 'retoc.exe')},
        'sdkInputSHA256': {path.relative_to(sdk).as_posix(): sha(path) for path in helpers + references[-2:]},
        'repairedLabelSHA256': label,
        'patchedHelperSHA256': {path.name: sha(path) for path in compiled_helpers if path not in helpers},
        'referencePack': pins['dotnetReferencePack'],
        'dotnetSDK': installed,
        'metadataSHA256': {name: sha(output / 'Assets' / name) for name in ('ModInfo.uasset', 'ModInfo.uexp')},
        'WindowsQualified': False, 'LinuxRuntimeQualified': False, 'publishedPayloadChanged': False,
    }
    if actor or extra_sources:
        receipt['trialOnly'] = True
        receipt['trialSourceSHA256'] = {path.name: sha(path) for path in sources}
    (output / 'build-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('dotnet', 'neorune-sdk', 'pack-tools', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    build_ui(args.dotnet, args.neorune_sdk, args.pack_tools, args.output)
    print('UI built with generated Mods-tab metadata; runtime qualification required. Nothing installed.')


if __name__ == '__main__':
    main()

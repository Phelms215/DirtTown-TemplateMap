#!/bin/bash
# Checks the map, draws preview.png and packs build/TemplateMap-<version>.zip, with the same thing unpacked beside it. Needs python3 with numpy.
set -e; cd "$(dirname "$0")"
python3 check.py --picture preview.png
rm -rf build; mkdir -p build/template_map; cp -r mod/* build/template_map/; cp LICENSE build/template_map/template_map_license.txt      # the loader names two mods that bring a file of the same name
python3 - <<'P'
import os, tomllib, zipfile
out = 'build/TemplateMap-%s.zip' % tomllib.load(open('mod/mod.toml', 'rb'))['version']
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for d, _, files in sorted(os.walk('build/template_map')):
        for f in sorted(files): z.write(os.path.join(d, f), os.path.relpath(os.path.join(d, f), 'build'))
print('packed', out)
P

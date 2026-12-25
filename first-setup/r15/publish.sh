#!/bin/bash
set -euo pipefail
tag=$1; kind=$2; notes=$3; out=$4; title=$5
flags=()
if [ "$kind" = prerelease ]; then flags+=(--prerelease); fi
gh release create "$tag" --repo "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" --draft "${flags[@]}" --title "$title" --notes-file "$notes" "$out"/*
gh api "repos/$GITHUB_REPOSITORY/releases?per_page=100" --paginate --slurp > "$out-list.json"
python3 - "$out-list.json" "$out" "$tag" "$kind" "$out-release.json" <<'CHECK'
import hashlib,json,pathlib,sys
rows=[r for page in json.load(open(sys.argv[1])) for r in page if r['tag_name']==sys.argv[3]]
assert len(rows)==1
r=rows[0]
assert r['draft'] and r['prerelease']==(sys.argv[4]=='prerelease')
assets={a['name']:a for a in r['assets']}
for p in pathlib.Path(sys.argv[2]).iterdir():
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    a=assets[p.name]
    assert a['state']=='uploaded' and a['size']==p.stat().st_size and a['digest']=='sha256:'+h.hexdigest(),p.name
json.dump(r,open(sys.argv[5],'w'))
CHECK
ID=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["id"])' "$out-release.json")
pre=false
if [ "$kind" = prerelease ]; then pre=true; fi
gh api --method PATCH "repos/$GITHUB_REPOSITORY/releases/$ID" -F draft=false -F prerelease="$pre" -f make_latest=false > "$out-published.json"
python3 -c 'import json,sys;r=json.load(open(sys.argv[1]));assert not r["draft"] and r["prerelease"]==(sys.argv[2]=="prerelease");print(r["html_url"])' "$out-published.json" "$kind"

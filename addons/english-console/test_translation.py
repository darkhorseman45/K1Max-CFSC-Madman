"""Host tests: exact U17 reconstruction and identical C++/JS display translations."""
import importlib.util,json,subprocess,sys,tempfile
from pathlib import Path
p=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('english_install',p/'install.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.verify_package()
with tempfile.TemporaryDirectory() as td:
    t=Path(td)
    m.reconstruct(Path(sys.argv[1]),t/'guppyscreen')
    mapping=json.loads((p/'source/translations.json').read_text())
    cases=[]
    for a,b in mapping.items():
        cases.extend([(a+':1',b+':1'),(json.dumps(a,ensure_ascii=True)[1:-1]+':1',b+':1')])
    cases += [('{"code":"FS5007","msg":"切刀掉线","values":[]}', '{"code":"FS5007","msg":"Cutter disconnected","values":[]}'),
              ('未知消息:1','未知消息:1'),('G1 X1 Y2','G1 X1 Y2')]
    (t/'cases.json').write_text(json.dumps(cases))
    subprocess.check_call(['node','-e', 'const r=require(process.argv[1]).render;for(const [s,e] of require(process.argv[2]))if(r(s)!==e)throw Error(s+" => "+r(s));',str(p/'source/english-console.js'),str(t/'cases.json')])
    (t/'test.cpp').write_text('#include "alliance_english_console.h"\n#include <iostream>\nint main(){std::string line;while(std::getline(std::cin,line)) std::cout<<alliance_english::render(line)<<"\\n";}')
    subprocess.check_call(['g++','-std=c++11','-I'+str(p/'source'),str(t/'test.cpp'),'-o',str(t/'test')])
    output=subprocess.check_output([str(t/'test')],input=('\n'.join(x[0] for x in cases)+'\n').encode()).decode().splitlines()
    assert output==[x[1] for x in cases], 'C++ render mismatch'
    print('PASS:',len(cases),'translation cases in both renderers; exact U17 delta reconstruction')

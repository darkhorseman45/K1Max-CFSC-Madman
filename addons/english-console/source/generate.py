#!/usr/bin/env python3
"""Generate identical translations for the two display-only renderers."""
import json
from pathlib import Path
here=Path(__file__).resolve().parent
mapping=json.loads((here/'translations.json').read_text())
# Literal and JSON-escaped Chinese messages are both seen in consoles.
pairs=[]
for key,val in sorted(mapping.items(),key=lambda x:-len(x[0])):
    pairs.append((key,val))
    escaped=json.dumps(key,ensure_ascii=True)[1:-1]
    if escaped!=key: pairs.append((escaped,val))
def c_literal(s):
    return json.dumps(s,ensure_ascii=False)
head='''// Generated from translations.json. Presentation only.
#pragma once
#include <string>
namespace alliance_english {
inline std::string render(std::string s) {
    static const char* const pairs[][2] = {
'''
head+=''.join('        {'+c_literal(k)+', '+c_literal(v)+'},\n' for k,v in pairs)
head+='''    };
    for (const auto& pair : pairs) {
        const std::string from(pair[0]), to(pair[1]);
        std::size_t p=0;
        while ((p=s.find(from,p))!=std::string::npos) {
            s.replace(p,from.size(),to);
            p+=to.size();
        }
    }
    return s;
}
}
'''
(here/'alliance_english_console.h').write_text(head)
js='''/* BEGIN ALLIANCE_CFS_ENGLISH_V1 */
;(()=>{
'use strict';
// Translate rendered text only. No API calls, command interception, or rewriting of responses.
const pairs = '''+json.dumps(pairs,ensure_ascii=False,separators=(',',':'))+''';
function render(s) {
  for (const [from,to] of pairs) {
    if (s.includes(from)) s=s.split(from).join(to);
  }
  return s;
}
if (typeof module === 'object' && module.exports) {
  module.exports={render};
  return;
}
if (typeof document === 'undefined' || globalThis.__allianceCfsEnglishV1) return;
globalThis.__allianceCfsEnglishV1=true;
const skip='script,style,textarea,input,select,option,[contenteditable]:not([contenteditable="false"])';
const relevant=/[\\u3400-\\u9fff]|\\\\u[0-9a-fA-F]{4}/;
function localize(node) {
  if (node.nodeType===3) {
    const p=node.parentElement;
    if (!p || p.closest(skip) || !relevant.test(node.data)) return;
    const t=render(node.data);
    if (t!==node.data) node.data=t;
  } else if (node.nodeType===1 && !node.closest(skip)) {
    const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()) localize(walker.currentNode);
  }
}
function start() {
  localize(document.body);
  const observer=new MutationObserver(records=>{
    for (const record of records) {
      if (record.type==='characterData') localize(record.target);
      else for (const node of record.addedNodes) localize(node);
    }
  });
  observer.observe(document.body,{childList:true,subtree:true,characterData:true});
}
if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',start,{once:true});
else start();
})();
/* END ALLIANCE_CFS_ENGLISH_V1 */
'''
(here/'english-console.js').write_text(js)
print(len(mapping),'native phrases;',len(pairs),'matching strings')

import React from 'react';
import type {Teacher,Group} from './data';

export function PendingSignatures({teachers,groups}:{teachers:Teacher[],groups:Group[]}){
 const pending=teachers.filter(t=>!groups.some(g=>g.members.includes(t.id)&&g.signatures.some(s=>s.teacher===t.id)));
 const joined=pending.filter(t=>groups.some(g=>g.members.includes(t.id)));
 const unjoined=pending.filter(t=>!groups.some(g=>g.members.includes(t.id)));
 return <section className="card pending-summary" aria-label="미서명 선생님 현황">
  <div className="section-title"><h2>아직 서명하지 않은 선생님</h2><span className="pill">전체 {pending.length}명</span></div>
  {!pending.length?<p>모든 선생님이 서명을 마쳤습니다. 🌷</p>:<>
   <h3>모임 참여 · 서명 대기 <span>{joined.length}명</span></h3>
   {joined.length?<ul>{joined.map(t=>{const g=groups.find(g=>g.members.includes(t.id))!;const organizer=teachers.find(t=>t.id===g.organizer);return <li key={t.id}><strong>{t.name}</strong><span>{organizer?.name}(주선자) · {g.name}</span></li>})}</ul>:<p>모임에 참여한 선생님은 모두 서명을 마쳤습니다.</p>}
   <h3>아직 모임에 참여하지 않음 <span>{unjoined.length}명</span></h3>
   {unjoined.length?<ul>{unjoined.map(t=><li key={t.id}><strong>{t.name}</strong><span>모임 참여 후 서명할 수 있습니다.</span></li>)}</ul>:<p>모든 선생님이 모임에 참여했습니다.</p>}
  </>}
 </section>;
}

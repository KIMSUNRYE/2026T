import React,{useState} from 'react';
import type {Group} from './data';
export function AdminMeetingDate({group,onSave}:{group:Group,onSave:(id:string,revision:number,date:string)=>Promise<boolean>}){
 const [editing,setEditing]=useState(false),[date,setDate]=useState(''),[revision,setRevision]=useState(0),[busy,setBusy]=useState(false);
 function open(){setDate(group.meetingDate);setRevision(group.revision);setEditing(true)}
 async function save(){setBusy(true);try{if(await onSave(group.id,revision,date))setEditing(false)}finally{setBusy(false)}}
 return <div className="admin-date-edit">{!editing?<button className="secondary" onClick={open}>모임 날짜 수정</button>:<div>
  <label>변경할 모임 날짜<input aria-label={group.name+' 모임 날짜 수정'} type="date" min="1900-01-01" max="9999-12-31" value={date} disabled={busy} onChange={e=>setDate(e.target.value)} onInput={e=>setDate(e.currentTarget.value)} onBlur={e=>setDate(e.currentTarget.value)}/></label>
  <p>기존 서명·참여자·금액은 유지됩니다.</p>
  {revision!==group.revision&&<p role="alert">모임 정보가 변경되었습니다. 닫고 다시 수정해 주세요.</p>}
  <div><button className="secondary" disabled={busy} onClick={()=>setEditing(false)}>닫기</button><button className="primary" disabled={busy||!date||date===group.meetingDate||revision!==group.revision} onClick={save}>{busy?'저장 중…':'날짜 저장'}</button></div>
 </div>}</div>;
}


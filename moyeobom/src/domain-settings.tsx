import React,{useEffect,useState} from 'react';
import {appFetch} from './transport';
export function DomainSettings({config,onSaved}:{config:{mode:string,domains:string[]}|null,onSaved:()=>Promise<unknown>}){
 const [mode,setMode]=useState('restricted'),[domains,setDomains]=useState(''),[note,setNote]=useState(''),[busy,setBusy]=useState(false);
 useEffect(()=>{if(config){setMode(config.mode);setDomains(config.domains.join(', '));}},[config?.mode,config?.domains.join(',')]);
 if(!config)return null;
 async function save(){setBusy(true);setNote('');try{const response=await appFetch('/api/groups',{method:'POST',body:JSON.stringify({action:'domainSettings',mode,domains})});const data=await response.json();if(!response.ok)throw Error(data.error);await onSaved();setNote('도메인 설정을 저장했습니다. 다음 API 요청부터 적용됩니다.');}catch(e:any){setNote(e.message);}finally{setBusy(false);}}
 return <section className="card"><h2>사용자 접속 도메인 설정</h2><p>모든 도메인 허용을 선택해도 명단에 등록된 Google 이메일만 접근할 수 있습니다.</p><p><label><input type="radio" name="domain-policy" checked={mode==='any'} onChange={()=>setMode('any')}/> 모든 도메인 허용</label></p><p><label><input type="radio" name="domain-policy" checked={mode==='restricted'} onChange={()=>setMode('restricted')}/> 지정 도메인만 허용</label></p>{mode==='restricted'&&<label>허용 이메일 도메인 (쉼표 구분)<input style={{width:'100%'}} value={domains} onChange={e=>setDomains(e.target.value)} placeholder="example.org, school.example"/></label>}<button className="primary" disabled={busy} onClick={save}>저장</button>{note&&<p role="status">{note}</p>}</section>;
}

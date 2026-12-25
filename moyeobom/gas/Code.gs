// Public distribution: the installer configures a NEW private spreadsheet and Google OAuth client.
const MAX_TEACHERS_=100;
const ROSTER_SHEET_ROWS_=MAX_TEACHERS_+1;
function escape_(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
// Public entry points enforce identity; helpers ending in _ are private to Apps Script.
function api(action,body){
  let lock;
  try {
    const user=identity_(body&&body.sessionToken);
    if(action==='logout'){CacheService.getScriptCache().remove(sessionKey_(body.sessionToken));return {ok:true};}
    if(typeof action!=='string'||!['read','sync','mutate','exportBackup'].includes(action))throw Error('지원하지 않는 요청입니다.');
    body=body||{};
    if(action==='mutate'&&body.action==='initialize'){admin_(user);return setup_();}
    lock=LockService.getScriptLock();lock.waitLock(20000);
    const book=SpreadsheetApp.openById(config_().sheet),state=load_(book),links=accountLinks_(state);
    if(action==='exportBackup'){admin_(user);return {ok:true,backup:makeBackup_(book,state)};}
    if(action==='sync'){
      admin_(user);const fresh=readRoster_(book);validateRosterChange_(state,fresh);state.roster=fresh;state.settings.syncedAt=new Date().toISOString();save_(book,state);
      return {ok:true,count:fresh.length};
    }
    const entitled=state.roster.find(t=>t.allowedEmail===user.email);
    if(!user.isAdmin&&!entitled)throw Error('명단에 등록된 이메일이 아닙니다. 관리자에게 등록을 요청해 주세요.');
    const me=state.roster.find(t=>t.allowedEmail===user.email&&t.id===links.find(link=>link.email===user.email)?.teacher);
    if(action==='mutate'){
      if(body.action==='domainSettings'){
        admin_(user);saveDomainSettings_(body);return {ok:true};
      }else if(body.action==='resetWorkspace'||body.action==='restoreWorkspace'){
        admin_(user);workspaceChange_(book,state,user,body);return {ok:true};
      }else if(body.action==='claimName'){
        claimName_(state,user,Number(body.teacher));
      }else if(body.action==='unlinkAccount'){
        admin_(user);const teacher=Number(body.teacher),link=links.find(x=>x.teacher===teacher);
        if(!link)throw Error('이미 계정 연결이 해제되었습니다. 명단을 새로 확인해 주세요.');
        state.events.push({event:'unlinkAccount',teacher,email:link.email,by:user.email,at:new Date().toISOString()});
        state.accountLinks=links.filter(x=>x.teacher!==teacher);
        // Drop obsolete pre-registration fields so an unlinked account cannot reappear.
        state.roster=state.roster.map(({email,...teacher})=>teacher);
      }else if(body.action==='resetAll'||body.action==='restoreReset'){
        admin_(user);resetMeetings_(state,user,body);
      }else if(body.action==='adminUpdateDate'){
        admin_(user);
        const group=state.groups.find(g=>g.id===body.id);
        if(!group)throw Error('모임을 찾을 수 없습니다. 새로고침 후 확인해 주세요.');
        if(body.revision!==group.revision)throw Error('모임이 변경되었습니다. 닫고 다시 수정해 주세요.');
        if(!validDate_(body.meetingDate))throw Error('올바른 모임일자를 선택해 주세요.');
        if(group.meetingDate!==body.meetingDate){
          state.events.push({event:'adminUpdateDate',group:group.id,by:user.email,at:new Date().toISOString(),before:group.meetingDate,after:body.meetingDate});
          group.meetingDate=body.meetingDate;group.revision++;
        }
      }else if(body.action==='printSettings'){
        admin_(user);const council=String(body.council||'').trim(),period=String(body.period||'').trim();
        if(council.length>60||period.length>80)throw Error('협의회명 60자, 날짜(기간) 80자 이내로 입력해 주세요.');
        const columns=body.printColumns===undefined?null:validatePrintColumns_(body.printColumns);
        state.settings.council=council;state.settings.period=period;
        if(columns)state.settings.printColumns=columns;
      }else{
        if(!me)throw Error('처음 한 번 본인 이름을 선택해 Google 계정을 연결해 주세요.');
        if(body.actor!==undefined&&Number(body.actor)!==me.id)throw Error('로그인한 본인의 이름으로만 진행할 수 있습니다.');
        mutate_(state,me,body);
      }
      save_(book,state);return {ok:true};
    }
    return view_(state,user,me);
  }catch(e){return {ok:false,error:String(e.message||'처리하지 못했습니다. 다시 시도해 주세요.')};}
  finally{if(lock)lock.releaseLock();}
}
function admin_(user){if(!user.isAdmin)throw Error('관리자 계정에서만 사용할 수 있습니다.');}
function backupSignature_(payload){
  const props=PropertiesService.getScriptProperties();let key=props.getProperty('WORKSPACE_BACKUP_KEY');
  if(!key){key=Utilities.getUuid()+Utilities.getUuid();props.setProperty('WORKSPACE_BACKUP_KEY',key);}
  return Utilities.base64Encode(Utilities.computeHmacSha256Signature(payload,key));
}
function makeBackup_(book,state){
  const payload=JSON.stringify({format:'moyeobom-full-backup',version:1,state,source:book.getSheetByName(config_().tab).getRange(4,1,ROSTER_SHEET_ROWS_,5).getValues()});
  return {payload,signature:backupSignature_(payload)};
}
function readBackup_(backup){
  if(!backup||typeof backup.payload!=='string'||backup.payload.length>8000000||typeof backup.signature!=='string'||backup.signature!==backupSignature_(backup.payload))throw Error('이 웹앱에서 저장한 원본 백업 파일을 선택해 주세요. 수정되거나 다른 앱에서 만든 백업은 복원할 수 없습니다.');
  const data=JSON.parse(backup.payload);
  if(data.format!=='moyeobom-full-backup'||data.version!==1||!data.state||!Array.isArray(data.source)||data.source.length<1||data.source.length>ROSTER_SHEET_ROWS_||data.source.some(r=>!Array.isArray(r)||r.length!==5))throw Error('지원하지 않는 백업 파일입니다.');
  while(data.source.length<ROSTER_SHEET_ROWS_)data.source.push(['','','','','']);
  return data;
}
function workspaceChange_(book,state,user,body){
  const source=book.getSheetByName(config_().tab),before=source.getRange(4,1,ROSTER_SHEET_ROWS_,5).getValues(),data=readBackup_(body.backup);
  let next,values;
  if(body.action==='resetWorkspace'){
    if(body.confirmation!=='명단까지 전체 초기화'||body.saved!==true)throw Error('백업 파일을 저장한 후 명단까지 전체 초기화를 입력해 주세요.');
    if(body.backup.payload!==makeBackup_(book,state).payload)throw Error('백업 후 자료가 변경되었습니다. 최신 백업을 다시 저장해 주세요.');
    next={version:2,roster:[],accountLinks:[],groups:[],events:[],settings:{}};
    values=before.map((row,i)=>i===0?row:row.map(()=>''));
  }else{
    if(body.confirmation!=='전체 복원')throw Error('전체 복원 확인 문구를 입력해 주세요.');
    if(state.roster.length||state.groups.length||state.accountLinks.length)throw Error('현재 자료가 남아 있습니다. 전체 초기화로 비운 뒤 복원해 주세요.');
    next=data.state;values=data.source;if(next.roster.some(t=>typeof t.allowedEmail!=='string'))throw Error('이 공개판에서 만든 백업만 복원할 수 있습니다.');
  }
  // Keep source and app state together; restore the originals on a failed write.
  try{source.getRange(4,1,ROSTER_SHEET_ROWS_,5).setValues(values.map(r=>r.map(v=>typeof v==='string'&&/^[=+@-]/.test(v)?"'"+v:v)));save_(book,next);}
  catch(error){source.getRange(4,1,ROSTER_SHEET_ROWS_,5).setValues(before.map(r=>r.map(v=>typeof v==='string'&&/^[=+@-]/.test(v)?"'"+v:v)));save_(book,state);throw error;}
}
function resetToken_(state){return JSON.stringify(state.groups.map(g=>[g.id,g.revision,g.signatures.map(s=>[s.teacher,s.signedAt])]));}
function rosterToken_(state){return JSON.stringify(state.roster.map(t=>[t.id,t.name,t.prize]));}
function resetMeetings_(state,user,body){
  const now=new Date().toISOString();
  if(body.action==='resetAll'){
    if(body.confirmation!=='전체 초기화')throw Error('확인 문구에 전체 초기화를 정확히 입력해 주세요.');
    if(body.resetToken!==resetToken_(state))throw Error('모임이나 서명이 변경되었습니다. 새로고침 후 다시 확인해 주세요.');
    if(!state.groups.length)throw Error('초기화할 모임이 없습니다.');
    state.resetArchives=state.resetArchives||[];
    const backup={id:Utilities.getUuid(),at:now,by:user.email,rosterToken:rosterToken_(state),groups:state.groups};
    state.resetArchives.push(backup);state.groups=[];
    state.events.push({event:'resetAll',backup:backup.id,by:user.email,at:now});
  }else{
    const backup=(state.resetArchives||[]).slice(-1)[0];
    if(!backup||backup.restoredAt||body.backupId!==backup.id)throw Error('복원할 직전 초기화 자료가 없습니다.');
    if(state.groups.length)throw Error('새 모임이 시작되어 복원할 수 없습니다.');
    if(backup.rosterToken!==rosterToken_(state))throw Error('명단이나 상금이 변경되어 복원할 수 없습니다. 초기화 당시 명단·상금으로 되돌린 뒤 다시 시도해 주세요.');
    state.groups=JSON.parse(JSON.stringify(backup.groups));state.groups.forEach(g=>g.revision++);
    backup.restoredAt=now;state.events.push({event:'restoreReset',backup:backup.id,by:user.email,at:now});
  }
}
function validatePrintColumns_(columns){
  const ids=['number','department','name','prize','group','organizer','meeting','signature','signed'];
  if(Array.isArray(columns)&&!columns.some(c=>c?.enabled))throw Error('출력할 열을 하나 이상 선택해 주세요.');
  if(Array.isArray(columns)&&columns.length===8&&!columns.some(c=>c?.id==='department'))columns=[...columns,{id:'department',label:'부서',enabled:true}];
  if(!Array.isArray(columns)||columns.length!==ids.length||new Set(columns.map(c=>c&&c.id)).size!==ids.length)throw Error('출력 열 설정을 다시 확인해 주세요.');
  const clean=ids.map(id=>{const c=columns.find(c=>c&&c.id===id);if(!c||typeof c.label!=='string'||typeof c.enabled!=='boolean'||!c.label.trim()||c.label.trim().length>40)throw Error('각 머릿글은 1~40자로 입력해 주세요.');return {id,label:c.label.trim(),enabled:c.enabled};});
  if(!clean.some(c=>c.enabled))throw Error('출력할 열을 하나 이상 선택해 주세요.');
  return clean;
}
function accountLinks_(state){
  if(!Array.isArray(state.accountLinks)){
    // Preserve prior verified account links when upgrading existing group/signature data.
    state.accountLinks=state.roster.filter(t=>t.email).map(t=>({teacher:t.id,email:String(t.email).trim().toLowerCase(),linkedAt:null}));
  }
  state.events=state.events||[];
  const links=state.accountLinks;
  if(links.some(x=>!Number.isInteger(x.teacher)||typeof x.email!=='string'||!validEmail_(x.email))||new Set(links.map(x=>x.teacher)).size!==links.length||new Set(links.map(x=>x.email)).size!==links.length)throw Error('계정 연결 자료를 확인해 주세요.');
  state.version=2;return links;
}
function claimName_(state,user,teacher){
  const links=accountLinks_(state),person=state.roster.find(t=>t.id===teacher);
  if(!person||person.allowedEmail!==user.email)throw Error('관리자가 현재 이메일에 등록한 본인 이름만 연결할 수 있습니다.');
  const mine=links.find(x=>x.email===user.email);
  if(mine){if(mine.teacher===teacher)return;throw Error('이미 다른 이름에 연결되어 있습니다. 관리자에게 계정 연결 초기화를 요청해 주세요.');}
  if(links.some(x=>x.teacher===teacher))throw Error('이미 다른 Google 계정에 연결된 이름입니다. 관리자에게 문의해 주세요.');
  if(state.roster.filter(t=>t.name===person.name).length>1)throw Error('동명이인은 관리자가 이름 뒤에 A·B 등을 붙여 구분한 뒤 선택해 주세요.');
  links.push({teacher,email:user.email,linkedAt:new Date().toISOString()});
  state.events.push({event:'claimName',teacher,email:user.email,at:new Date().toISOString()});
}
function readRoster_(book){
  const tab=book.getSheetByName(config_().tab);if(!tab)throw Error('명단 시트를 찾을 수 없습니다.');
  const values=tab.getRange(4,1,ROSTER_SHEET_ROWS_,5).getValues();
  if(JSON.stringify(values[0].slice(0,3))!==JSON.stringify(['고유번호','이름','상금(원)']))throw Error('명단 시트의 A4:C4 머리글을 확인해 주세요.');
  const hasDepartment=values[0][3]==='부서';if(values[0][4]!=='연결 이메일')throw Error('명단 E4에 연결 이메일 머리글을 설정해 주세요.');
  const list=values.slice(1).filter(r=>r[1]!==''&&r[1]!=null).map(r=>({id:Number(r[0]),name:String(r[1]).trim(),prize:r[2]===''?null:Number(r[2]),dept:hasDepartment?String(r[3]||'').trim():'',allowedEmail:String(r[4]||'').trim().toLowerCase()}));
  if(list.length>MAX_TEACHERS_||list.some(t=>!Number.isInteger(t.id)||t.id<1||t.name.length<1||t.name.length>30||t.dept.length>30||t.prize!==null&&(!Number.isSafeInteger(t.prize)||t.prize<0||t.prize>100000000)))throw Error('명단의 고유번호·이름·상금을 확인해 주세요.');
  if(list.some(t=>t.allowedEmail&&!validEmail_(t.allowedEmail))||new Set(list.filter(t=>t.allowedEmail).map(t=>t.allowedEmail)).size!==list.filter(t=>t.allowedEmail).length)throw Error('연결 이메일 형식 또는 중복을 확인해 주세요.');
  if(new Set(list.map(t=>t.id)).size!==list.length)throw Error('고유번호가 중복되었습니다.');
  if(new Set(list.map(t=>t.name)).size!==list.length)throw Error('동명이인은 이름 뒤에 A·B 등을 붙여 구분해 주세요. 예: 김민준A, 김민준B');
  return list;
}
function validateRosterChange_(state,fresh){
  for(const old of state.roster){
    const next=fresh.find(t=>t.id===old.id);
    if((!next||old.allowedEmail!==next.allowedEmail)&&accountLinks_(state).some(link=>link.teacher===old.id))throw Error(old.name+' 선생님은 계정이 연결되어 있습니다. 계정 연결을 먼저 초기화한 뒤 삭제해 주세요.');
    const joined=state.groups.some(g=>g.members.includes(old.id));if(!joined)continue;
    if(!next||old.name!==next.name||old.allowedEmail!==next.allowedEmail)throw Error(old.name+' 선생님은 이미 조인되어 이름·연결 이메일 변경 또는 삭제가 불가능합니다.');
  }
}
function load_(book){
  const sheet=book.getSheetByName(config_().store);
  if(!sheet)throw Error('관리자용 화면에서 새 명단 초기 설정을 먼저 실행해 주세요.');
  const count=Number(sheet.getRange('A2').getValue());
  if(!Number.isInteger(count)||count<1||count>200)throw Error('저장된 자료를 읽을 수 없습니다. 관리자에게 문의해 주세요.');
  const parts=sheet.getRange(2,2,1,count).getValues()[0];
  if(parts.some(p=>typeof p!=='string'))throw Error('저장된 자료 형식을 확인해 주세요.');
  const encoded=parts[0].startsWith('S1:');
  if(encoded&&parts.some(p=>!p.startsWith('S1:')))throw Error('저장된 자료 형식을 확인해 주세요.');
  return JSON.parse(parts.map(p=>encoded?p.slice(3):p).join(''));
}
function save_(book,state){
  const text=JSON.stringify(state),parts=text.match(/[\s\S]{1,40000}/g)||['{}'];
  if(parts.length>200)throw Error('자료 용량이 가득 찼습니다. 관리자에게 문의해 주세요.');
  const sheet=book.getSheetByName(config_().store);
  if(sheet.getMaxColumns()<parts.length+1)sheet.insertColumnsAfter(sheet.getMaxColumns(),parts.length+1-sheet.getMaxColumns());
  // Prefix every fragment so spreadsheet formula syntax in user text stays inert.
  sheet.getRange(2,1,1,parts.length+1).setValues([[parts.length,...parts.map(p=>'S1:'+p)]]);SpreadsheetApp.flush();
}
function setup_(){
  console.log('모여봄 setup: Google 계정·명단 시트 초기 설정을 시작합니다.');
  ScriptApp.requireScopes(ScriptApp.AuthMode.FULL, ['https://www.googleapis.com/auth/spreadsheets','https://www.googleapis.com/auth/userinfo.email']);
  const user=installer_();admin_(user);const lock=LockService.getScriptLock();lock.waitLock(20000);
  try {
    const book=SpreadsheetApp.openById(config_().sheet);createRoster_(book);
    const roster=readRoster_(book);let store=book.getSheetByName(config_().store);
    if(store){console.log('모여봄 초기 설정 확인 완료. 기존 자료를 보존했습니다.');return {ok:true,message:'기존 자료를 보존했습니다. 웹앱에서 명단 불러오기를 사용하세요.'};}
    store=book.insertSheet(config_().store);store.getRange('A1').setValue('앱 내부 자료 — 수정하지 마세요');store.hideSheet();
    save_(book,{version:2,roster,accountLinks:[],groups:[],events:[],settings:{syncedAt:new Date().toISOString()}});
    console.log('모여봄 초기 설정 완료: '+roster.length+'명 명단과 계정 연결을 저장했습니다.');
    return {ok:true,message:'명단 준비 완료. E열에 사용자 이메일을 설정하고 명단을 반영한 후 접속하세요.'};
  }finally{lock.releaseLock();}
}
// Read-only diagnostic for the owner in the Apps Script editor.
function checkAuthorization_(){
  const user=installer_();admin_(user);
  const info=ScriptApp.getAuthorizationInfo(ScriptApp.AuthMode.FULL,['https://www.googleapis.com/auth/spreadsheets','https://www.googleapis.com/auth/userinfo.email']);
  console.log('Google 승인 상태: '+info.getAuthorizationStatus());
  const url=info.getAuthorizationUrl();
  if(url)console.log('Google에서 발급한 승인 주소: '+url);
  else console.log('필요한 권한은 이미 승인되었습니다. setup 실행 결과를 확인하세요.');
}
function validDate_(v){if(typeof v!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(v)||v<'1900-01-01'||v>'9999-12-31')return false;const d=new Date(v+'T00:00:00Z');return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===v;}
function mutate_(state,me,b){
  const own=state.groups.find(g=>g.members.includes(me.id));
  const now=new Date().toISOString();
  if(b.action==='create'){
    if(own)throw Error('이미 모임에 조인되어 있습니다.');
    if(!validDate_(b.meetingDate))throw Error('올바른 모임일자를 선택해 주세요.');
    if(!Array.isArray(b.members))throw Error('참여자를 선택해 주세요.');
    const members=[...new Set([me.id,...b.members])].sort((a,c)=>a-c);
    if(members.length>MAX_TEACHERS_||members.some(id=>!Number.isInteger(id)||!state.roster.some(t=>t.id===id)))throw Error('모임 참여자를 확인해 주세요.');
    if(state.groups.some(g=>g.members.some(id=>members.includes(id))))throw Error('다른 모임에 먼저 조인된 선생님이 있습니다. 새로 확인해 주세요.');
    const words=['도란','몽글','방긋','반짝','다솜','새봄','온기','한입','수다','한뜻'];let name=words[Math.floor(Math.random()*words.length)];if(state.groups.some(g=>g.name===name))name+=' '+words[Math.floor(Math.random()*words.length)];
    state.groups.push({id:Utilities.getUuid(),name,organizer:me.id,members,created:now,meetingDate:b.meetingDate,revision:0,signatures:[]});return;
  }
  const group=state.groups.find(g=>g.id===b.id);
  if(!group||own!==group)throw Error('본인이 조인된 모임에서만 진행할 수 있습니다.');
  if(b.revision!==group.revision)throw Error('모임이 변경되었습니다. 새로고침 후 다시 시도해 주세요.');
  if(b.action==='sign'){
    if(me.prize===null)throw Error('상금이 입력되지 않았습니다. 관리자에게 문의해 주세요.');
    if(group.signatures.some(s=>s.teacher===me.id))throw Error('이미 서명했습니다.');
    const strokes=b.strokes;
    if(!Array.isArray(strokes)||strokes.length>200||strokes.some(s=>!Array.isArray(s)||s.some(p=>!p||!Number.isFinite(p.x)||!Number.isFinite(p.y)||p.x<0||p.x>1||p.y<0||p.y>1)))throw Error('올바른 서명을 작성해 주세요.');
    const points=strokes.flat();if(points.length<8||points.length>20000||JSON.stringify(strokes).length>45000||Math.max(...points.map(p=>p.x))-Math.min(...points.map(p=>p.x))<.02)throw Error('서명을 다시 작성해 주세요. 너무 복잡한 서명은 간단히 작성해 주세요.');
    group.signatures.push({teacher:me.id,strokes,signedAt:now});return;
  }
  if(group.organizer!==me.id)throw Error('이 모임의 주선자만 변경할 수 있습니다.');
  if(b.action==='cancelGroup'){
    if(b.confirmation!=='모임 취소')throw Error('모임 전체 취소 확인이 필요합니다.');
    state.events.push({event:'cancelGroup',group:group.id,by:me.id,at:now,snapshot:JSON.parse(JSON.stringify(group))});
    state.groups=state.groups.filter(g=>g.id!==group.id);return;
  }else if(b.action==='updateDate'){
    if(!validDate_(b.meetingDate))throw Error('올바른 모임일자를 선택해 주세요.');group.meetingDate=b.meetingDate;
  }else if(b.action==='removeMember'){
    const target=Number(b.teacher);if(target===me.id||!group.members.includes(target))throw Error('취소할 참여자를 확인해 주세요. 주선자 본인은 취소할 수 없습니다.');
    state.events.push({event:'cancel',group:group.id,teacher:target,by:me.id,at:now,signature:group.signatures.find(s=>s.teacher===target)||null});
    group.members=group.members.filter(id=>id!==target);group.signatures=group.signatures.filter(s=>s.teacher!==target);
  }else if(b.action==='addMembers'){
    if(!Array.isArray(b.members)||!b.members.length)throw Error('추가할 선생님을 선택해 주세요.');
    const added=[...new Set(b.members)];if(added.some(id=>!Number.isInteger(id)||!state.roster.some(t=>t.id===id)||state.groups.some(g=>g.members.includes(id))))throw Error('이미 조인된 선생님은 추가할 수 없습니다.');
    if(group.members.length+added.length>MAX_TEACHERS_)throw Error('최대 '+MAX_TEACHERS_+'명까지 참여할 수 있습니다.');group.members.push(...added);group.members.sort((a,c)=>a-c);
  }else throw Error('지원하지 않는 요청입니다.');
  group.revision++;
}
function view_(state,user,me){
  const sum=ids=>ids.reduce((n,id)=>n+(state.roster.find(t=>t.id===id)?.prize||0),0);
  const links=accountLinks_(state),backup=(state.resetArchives||[]).slice(-1)[0];
  return {ok:true,session:{email:user.email,isAdmin:user.isAdmin,teacherId:me?.id||null},appUrl:ScriptApp.getService().getUrl(),adminUrl:user.isAdmin?ScriptApp.getService().getUrl()+'?mode=admin':'',sheetUrl:user.isAdmin?'https://docs.google.com/spreadsheets/d/'+config_().sheet+'/edit':'',domainConfig:user.isAdmin?{mode:config_().mode,domains:config_().domains}:null,settings:user.isAdmin?state.settings:{},resetInfo:user.isAdmin?{token:resetToken_(state),backup:backup&&!backup.restoredAt?{id:backup.id,at:backup.at,count:backup.groups.length,canRestore:!state.groups.length&&backup.rosterToken===rosterToken_(state)}:null}:null,
    teachers:state.roster.map(t=>({id:t.id,name:t.name,realName:t.name,canClaim:t.allowedEmail===user.email,accountLinked:links.some(link=>link.teacher===t.id),dept:user.isAdmin?(t.dept||''):'',prize:t.prize,groupId:state.groups.find(g=>g.members.includes(t.id))?.id||null})),
    groups:state.groups.filter(g=>user.isAdmin||g.members.includes(me?.id)).map(g=>({...g,signatures:g.signatures.map(s=>({...s,strokes:user.isAdmin||s.teacher===me?.id?s.strokes:[]})),expected:sum(g.members),confirmed:sum(g.signatures.map(s=>s.teacher)),missingPrize:g.members.filter(id=>state.roster.find(t=>t.id===id)?.prize===null).length}))};
}


function createRoster_(book){
  if(book.getSheetByName(config_().tab))return;
  const tab=book.insertSheet(config_().tab);tab.getRange('A1').setValue('모여봄 — 예시 명단 (배포 전 실제 승인된 명단으로 교체)');
  tab.getRange(4,1,1,5).setValues([['고유번호','이름','상금(원)','부서','연결 이메일']]);
  const surnames=['김','이','박','최','정','윤','강','조','한','신'];
  const given=['하늘','바다','나무','별빛','햇살','구름','달빛','새봄','솔빛','연두','여울','가람','이슬','하람','다온','보라','푸름','미르','라온','도담'];
  const used=new Set(),names=[];while(names.length<30){const name='가상 '+surnames[Math.floor(Math.random()*surnames.length)]+given[Math.floor(Math.random()*given.length)];if(used.has(name))continue;used.add(name);const i=names.length;names.push([i+1,name,10000+(i%3)*5000,'예시부서'+(i%3+1),'']);}
  tab.getRange(5,1,names.length,5).setValues(names);
}

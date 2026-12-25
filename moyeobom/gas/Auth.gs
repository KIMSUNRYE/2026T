// Install this release into a NEW Apps Script project. No production IDs or credentials.
function validEmail_(value){return typeof value==='string'&&/^[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+$/.test(value)&&value.length<=254;}
function normalizeDomains_(mode,raw){
  if(!['any','restricted'].includes(mode))throw Error('도메인 정책을 선택해 주세요.');
  const domains=String(raw||'').split(/[\s,;]+/).map(d=>d.trim().toLowerCase()).filter(Boolean);
  if(domains.some(d=>d.length>253||!/^([a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/.test(d)))throw Error('올바른 이메일 도메인을 입력해 주세요.');
  if(mode==='restricted'&&!domains.length)throw Error('허용 도메인을 한 개 이상 입력해 주세요.');
  return [...new Set(domains)];
}
function config_(){
  const p=PropertiesService.getScriptProperties();
  const admin=String(p.getProperty('ADMIN_EMAIL')||'').trim().toLowerCase(),sheet=String(p.getProperty('SHEET_ID')||'').trim();
  const mode=p.getProperty('DOMAIN_MODE')||'restricted',domains=normalizeDomains_(mode,p.getProperty('ALLOWED_DOMAINS'));
  const clientId=String(p.getProperty('GOOGLE_CLIENT_ID')||'').trim(),clientSecret=String(p.getProperty('GOOGLE_CLIENT_SECRET')||'').trim();
  if(!validEmail_(admin)||!sheet||!clientId||!clientSecret)throw Error('관리자 설정이 완료되지 않았습니다. 설치 안내를 확인해 주세요.');
  return {admin,sheet,mode,domains,clientId,clientSecret,tab:'명단',store:'_모여봄_데이터'};
}
function domainAllowed_(email,c){
  return validEmail_(email)&&(c.mode==='any'||c.domains.includes(email.slice(email.lastIndexOf('@')+1)));
}
function saveDomainSettings_(body){
  const domains=normalizeDomains_(body.mode,body.domains);
  PropertiesService.getScriptProperties().setProperties({DOMAIN_MODE:body.mode,ALLOWED_DOMAINS:domains.join(',')});
}
function installer_(){
  const c=config_(),email=String(Session.getEffectiveUser().getEmail()||'').trim().toLowerCase();
  if(!email||email!==c.admin)throw Error('지정된 관리자 계정에서 초기 설정을 실행해 주세요.');
  return {email,isAdmin:true};
}
function randomToken_(){return (Utilities.getUuid()+Utilities.getUuid()).replace(/-/g,'');}
function sessionKey_(token){return 'session:'+token;}
function identity_(token){
  if(typeof token!=='string'||!/^[a-f0-9]{64}$/i.test(token))throw Error('로그인 세션이 없습니다. 접속 주소에서 다시 로그인해 주세요.');
  const value=CacheService.getScriptCache().get(sessionKey_(token));
  if(!value)throw Error('로그인 세션이 만료되었습니다. 접속 주소에서 다시 로그인해 주세요.');
  const session=JSON.parse(value),c=config_();
  if(session.expiresAt<Date.now()||!validEmail_(session.email))throw Error('로그인 세션이 만료되었습니다.');
  const isAdmin=session.mode==='admin'&&session.email===c.admin;
  if(session.mode==='admin'&&!isAdmin)throw Error('관리자 계정만 접속할 수 있습니다.');
  if(!isAdmin&&!domainAllowed_(session.email,c))throw Error('허용되지 않은 도메인입니다.');
  return {email:session.email,isAdmin};
}
function loginPage_(message){
  const url=ScriptApp.getService().getUrl();
  const html='<!doctype html><html lang="ko"><head><base target="_top"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"></head><body style="font:16px system-ui;background:#f8f5ed;color:#29483b"><main style="max-width:560px;margin:6vh auto;padding:30px;background:#fff;border-radius:20px;box-shadow:0 10px 52px #ddd"><h1>🌷 모여봄</h1><p>Google 계정으로 로그인하세요. 사용자용과 관리자용 주소가 분리되어 있습니다.</p><p style="color:#865430">'+escape_(message||'')+'</p><p><a target="_top" href="'+escape_(url+'?login=user')+'">사용자용 로그인</a></p><p><a target="_top" href="'+escape_(url+'?login=admin')+'">관리자용 로그인</a></p></main></body></html>';
  return HtmlService.createHtmlOutput(html).setTitle('모여봄 로그인');
}
function showLoginLink_(mode){
  const c=config_(),state=randomToken_(),verifier=randomToken_(),cache=CacheService.getScriptCache(),redirect=ScriptApp.getService().getUrl();
  cache.put('oauth:'+state,JSON.stringify({mode,verifier}),300);
  const challenge=Utilities.base64EncodeWebSafe(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256,verifier)).replace(/=+$/,'');
  const params={client_id:c.clientId,redirect_uri:redirect,response_type:'code',scope:'openid email',state,code_challenge:challenge,code_challenge_method:'S256',prompt:'select_account'};
  const auth='https://accounts.google.com/o/oauth2/v2/auth?'+Object.keys(params).map(k=>encodeURIComponent(k)+'='+encodeURIComponent(params[k])).join('&');
  return HtmlService.createHtmlOutput('<!doctype html><html lang="ko"><head><base target="_top"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="font:16px system-ui;padding:2rem"><h2>모여봄 '+(mode==='admin'?'관리자':'사용자')+' 로그인</h2><p><a target="_top" rel="noreferrer" href="'+escape_(auth)+'">Google 계정 선택하기</a></p><p>5분 이내에 로그인해 주세요.</p></body></html>').setTitle('모여봄 계정 선택');
}
function consumeState_(state){
  if(typeof state!=='string'||!/^[a-f0-9]{64}$/i.test(state))throw Error('로그인 요청이 유효하지 않습니다.');
  const lock=LockService.getScriptLock();lock.waitLock(10000);
  try{const cache=CacheService.getScriptCache(),key='oauth:'+state,value=cache.get(key);cache.remove(key);if(!value)throw Error('로그인 요청이 만료되었습니다. 다시 로그인해 주세요.');return JSON.parse(value);}
  finally{lock.releaseLock();}
}
function oauthCallback_(parameters){
  const flow=consumeState_(parameters.state),c=config_();
  const raw=UrlFetchApp.fetch('https://oauth2.googleapis.com/token',{method:'post',payload:{code:parameters.code,client_id:c.clientId,client_secret:c.clientSecret,redirect_uri:ScriptApp.getService().getUrl(),grant_type:'authorization_code',code_verifier:flow.verifier},muteHttpExceptions:true,followRedirects:false});
  if(raw.getResponseCode()!==200)throw Error('Google 인증을 완료하지 못했습니다. 새로 로그인해 주세요.');
  const access=JSON.parse(raw.getContentText()).access_token;
  if(typeof access!=='string'||!access)throw Error('Google 인증 응답을 확인할 수 없습니다.');
  const info=UrlFetchApp.fetch('https://openidconnect.googleapis.com/v1/userinfo',{headers:{Authorization:'Bearer '+access},muteHttpExceptions:true,followRedirects:false});
  if(info.getResponseCode()!==200)throw Error('Google 계정 확인에 실패했습니다.');
  const account=JSON.parse(info.getContentText()),email=String(account.email||'').trim().toLowerCase();
  if(account.email_verified!==true||!validEmail_(email))throw Error('확인된 Google 이메일이 필요합니다.');
  if(flow.mode==='admin'&&email!==c.admin)throw Error('관리자 계정만 이용할 수 있습니다.');
  if(flow.mode==='user'&&!domainAllowed_(email,c))throw Error('허용되지 않은 도메인입니다.');
  const sessionToken=randomToken_(),mode=flow.mode;
  CacheService.getScriptCache().put(sessionKey_(sessionToken),JSON.stringify({email,mode,expiresAt:Date.now()+21600000}),21600);
  const index=HtmlService.createHtmlOutputFromFile('Index').getContent();
  const html=index.replace('"__MOY_TOKEN_PLACEHOLDER_5a62e4__"',JSON.stringify(sessionToken)).replace('"__MOY_MODE_PLACEHOLDER_5a62e4__"',JSON.stringify(mode));
  return HtmlService.createHtmlOutput(html).setTitle('모여봄 '+(mode==='admin'?'관리자용':'사용자용')).addMetaTag('viewport','width=device-width, initial-scale=1');
}
function doGet(e){
  try{
    const q=(e&&e.parameter)||{};
    if(q.error)return loginPage_('Google 로그인 취소 또는 거부');
    if(q.code)return oauthCallback_(q);
    if(q.login==='user'||q.login==='admin')return showLoginLink_(q.login);
    if(q.mode==='admin')return showLoginLink_('admin');
    return loginPage_('');
  }catch(err){return loginPage_('로그인 또는 설치 설정을 확인해 주세요. 다시 시도하거나 관리자에게 문의하세요.');}
}

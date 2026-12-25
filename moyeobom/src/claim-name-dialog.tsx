import React,{useEffect,useRef} from 'react';

export function ClaimNameDialog({name,email,joined,busy,error,onCancel,onConfirm}:{name:string,email?:string,joined:boolean,busy:boolean,error:string,onCancel:()=>void,onConfirm:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null);
 useEffect(()=>{const node=dialog.current;if(node&&!node.open)node.showModal();return()=>{if(node?.open)node.close()}},[]);
 return <dialog ref={dialog} className="claim-name-dialog" aria-labelledby="claim-name-title" aria-describedby="claim-name-description" onCancel={e=>{e.preventDefault();if(!busy)onCancel()}}>
  <span className="eyebrow">본인 이름 확인</span>
  <h2 id="claim-name-title">{name} 선생님이 맞으신가요?</h2>
  <p id="claim-name-description">선택한 이름과 현재 로그인한 Google 계정을 연결합니다.</p>
  <div className="claim-account"><strong>{name}</strong><span>{email}</span></div>
  {joined&&<p className="claim-joined">이미 모임에 조인된 이름입니다. 본인 이름을 연결하면 참여한 모임에서 서명할 수 있습니다.</p>}
  <p className="claim-help">다음 접속부터 이 이름으로 자동 인식합니다. 본인 이름이 아니라면 다시 선택해 주세요.</p>
  {error&&<p className="inline-error" role="alert">{error}</p>}
  <div className="claim-actions"><button type="button" className="secondary" disabled={busy} onClick={onCancel}>다시 선택</button><button type="button" className="primary" autoFocus disabled={busy} onClick={onConfirm}>{busy?'연결 중…':'본인 이름으로 연결하기'}</button></div>
 </dialog>;
}

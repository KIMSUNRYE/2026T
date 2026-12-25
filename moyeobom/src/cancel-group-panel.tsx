import React,{useEffect,useRef,useState} from 'react';
function CancelGroupDialog({name,members,signatures,busy,error,onCancel,onConfirm}:{name:string,members:number,signatures:number,busy:boolean,error:string,onCancel:()=>void,onConfirm:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null);
 useEffect(()=>{const node=dialog.current;if(node&&!node.open)node.showModal();return()=>{if(node?.open)node.close()}},[]);
 return <dialog ref={dialog} className="claim-name-dialog" aria-labelledby="cancel-group-title" onCancel={e=>{e.preventDefault();if(!busy)onCancel()}}><span className="eyebrow">모임 전체 취소</span><h2 id="cancel-group-title">‘{name}’ 모임을 취소할까요?</h2><p>주선자를 포함한 <strong>{members}명 모두</strong> 모임 미참여 상태로 돌아갑니다. 다른 모임에 조인하거나 새 모임을 만들 수 있습니다.</p><p className="claim-joined">이 모임의 서명 {signatures}건과 확정 금액은 현재 현황과 서명부에서 제외됩니다. 다시 참여하면 새로 서명해야 합니다.</p><p className="claim-help">이름·상금·Google 계정 연결과 다른 모임은 유지됩니다.</p>{error&&<p role="alert" className="inline-error">{error}</p>}<div className="claim-actions"><button className="secondary" disabled={busy} onClick={onCancel}>돌아가기</button><button className="danger" disabled={busy} onClick={onConfirm}>{busy?'취소 중…':'모임 전체 취소 확정'}</button></div></dialog>;
}
export function CancelGroupPanel({name,members,signatures,busy,error,onConfirm}:{name:string,members:number,signatures:number,busy:boolean,error:string,onConfirm:()=>Promise<boolean>}){
 const [open,setOpen]=useState(false);
 return <div className="cancel-group-panel"><p>주선자를 포함한 모든 선생님의 참여를 취소하려면 모임 전체를 취소하세요.</p><button className="danger" disabled={busy} onClick={()=>setOpen(true)}>모임 전체 취소</button>{open&&<CancelGroupDialog name={name} members={members} signatures={signatures} busy={busy} error={error} onCancel={()=>setOpen(false)} onConfirm={async()=>{if(await onConfirm())setOpen(false)}}/>}</div>;
}

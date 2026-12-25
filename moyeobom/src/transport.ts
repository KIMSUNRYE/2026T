declare const google:any;
export async function appFetch(url:string,options?:{method?:string,body?:string,headers?:unknown}){
 const method=url==='/api/logout'?'logout':url==='/api/sheet'?'sync':options?.method==='POST'?'mutate':'read';
 const body=options?.body?JSON.parse(options.body):{};
 const result:any=await new Promise((resolve,reject)=>{
   if(typeof google==='undefined'||!google.script?.run){reject(Error('Google 배포 주소에서 Google 계정으로 열어 주세요.'));return;}
   google.script.run.withSuccessHandler(resolve).withFailureHandler((e:any)=>reject(Error(e.message||'Google 연결을 확인해 주세요.'))).api(method,{...body,sessionToken:(window as any).__MOY_SESSION});
 });
 return {ok:result?.ok!==false,json:async()=>result};
}

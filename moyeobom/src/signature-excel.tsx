import React,{useState} from 'react';
import JSZip from 'jszip';
import type {Teacher,Group,Stroke} from './data';
import {printDefaults,type PrintColumn} from './print-layout';

const ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const declaration='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
const esc=(v:unknown)=>String(v??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&apos;');
const letter=(i:number)=>String.fromCharCode(65+i);
type ExportProps={teachers:Teacher[],groups:Group[],council:string,period:string,columns:PrintColumn[]};
function signaturePng(strokes:Stroke[]){
 const canvas=document.createElement('canvas');canvas.width=700;canvas.height=240;
 const ctx=canvas.getContext('2d');if(!ctx)throw Error('서명 이미지를 만들 수 없습니다.');
 ctx.strokeStyle='#253c35';ctx.lineWidth=2.6;ctx.lineCap='round';ctx.lineJoin='round';
 for(const stroke of strokes){if(!stroke.length)continue;ctx.beginPath();ctx.moveTo(stroke[0].x*700,stroke[0].y*240);for(const p of stroke.slice(1))ctx.lineTo(p.x*700,p.y*240);ctx.stroke();}
 return canvas.toDataURL('image/png').split(',')[1];
}
export async function createSignatureWorkbook({teachers,groups,council,period,columns}:ExportProps,toPng=signaturePng){
 const visible=columns.filter(c=>c.enabled);if(!visible.length)throw Error('다운로드할 열을 하나 이상 선택해 주세요.');
 const zip=new JSZip(),last=letter(visible.length-1),rows:string[]=[],images:{row:number,col:number,id:number}[]=[];
 const cell=(value:unknown,col:number,row:number,style=0)=>typeof value==='number'&&Number.isFinite(value)?`<c r="${letter(col)}${row}" s="${style}"><v>${value}</v></c>`:`<c r="${letter(col)}${row}" s="${style}" t="inlineStr"><is><t xml:space="preserve">${esc(value)}</t></is></c>`;
 const heading=(row:number,value:string,style=0,height=23)=>rows.push(`<row r="${row}" ht="${height}" customHeight="1">${cell(value,0,row,style)}</row>`);
 heading(1,'서명부',1,30);heading(2,'협의회명 : '+council);heading(3,'날짜(기간) : '+period);
 heading(4,`전체 ${teachers.length}명 · 서명 완료 ${groups.reduce((n,g)=>n+g.signatures.length,0)}명 · 서명 확정 금액 ${groups.reduce((n,g)=>n+g.confirmed,0).toLocaleString('ko-KR')}원`);
 rows.push(`<row r="6" ht="30" customHeight="1">${visible.map((c,j)=>cell(c.label.trim()||printDefaults.find(d=>d[0]===c.id)?.[1],j,6,2)).join('')}</row>`);
 teachers.forEach((t,i)=>{
  const row=i+7,g=groups.find(g=>g.id===t.groupId),s=g?.signatures.find(s=>s.teacher===t.id);
  const values:Record<string,unknown>={number:i+1,department:t.dept||'',name:t.name,prize:t.prize===null?'미입력':t.prize,group:g?.name||'미조인',organizer:g?teachers.find(t=>t.id===g.organizer)?.name:'—',meeting:g?.meetingDate?.replaceAll('-','.')||'—',signed:s?new Intl.DateTimeFormat('ko-KR',{month:'2-digit',day:'2-digit',timeZone:'Asia/Seoul'}).format(new Date(s.signedAt)):'—',signature:''};
  rows.push(`<row r="${row}" ht="25" customHeight="1">${visible.map((c,j)=>{
   if(c.id==='signature'&&s){const id=images.length+1;zip.file(`xl/media/signature${id}.png`,toPng(s.strokes),{base64:true});images.push({row:row-1,col:j,id});}
   return cell(values[c.id],j,row,c.id==='prize'?4:3);
  }).join('')}</row>`);
 });
 const noteRow=teachers.length+8;heading(noteRow,'위 협의회 참여 사실을 확인하고 본인이 직접 서명하였습니다. 확정 금액은 서명 완료자의 상금 합계입니다.',0,32);
 const widths:Record<string,number>={number:7,department:18,name:14,prize:16,group:18,organizer:14,meeting:17,signature:22,signed:13};
 const merges=visible.length>1?[1,2,3,4,noteRow].map(r=>`<mergeCell ref="A${r}:${last}${r}"/>`).join(''):'';
 zip.file('xl/worksheets/sheet1.xml',declaration+`<worksheet xmlns="${ns}" xmlns:r="${rel}"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><dimension ref="A1:${last}${noteRow}"/><sheetViews><sheetView workbookViewId="0" showGridLines="0"><pane ySplit="6" topLeftCell="A7" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetFormatPr defaultRowHeight="25"/><cols>${visible.map((c,i)=>`<col min="${i+1}" max="${i+1}" width="${widths[c.id]||16}" customWidth="1"/>`).join('')}</cols><sheetData>${rows.join('')}</sheetData>${merges?`<mergeCells count="5">${merges}</mergeCells>`:''}<printOptions horizontalCentered="1"/><pageMargins left="0.25" right="0.25" top="0.35" bottom="0.35" header="0.1" footer="0.1"/><pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="1"/>${images.length?'<drawing r:id="rId1"/>':''}</worksheet>`);
 zip.file('xl/styles.xml',declaration+`<styleSheet xmlns="${ns}"><fonts count="3"><font><sz val="10"/><name val="맑은 고딕"/></font><font><b/><sz val="20"/><name val="맑은 고딕"/></font><font><b/><sz val="10"/><name val="맑은 고딕"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFFFF4D9"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="2"><border/><border><left style="thin"><color rgb="FFD6D9CE"/></left><right style="thin"><color rgb="FFD6D9CE"/></right><top style="thin"><color rgb="FFD6D9CE"/></top><bottom style="thin"><color rgb="FFD6D9CE"/></bottom></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf><xf numFmtId="0" fontId="2" fillId="2" borderId="1" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf numFmtId="3" fontId="0" fillId="0" borderId="1" xfId="0" applyAlignment="1"><alignment horizontal="right" vertical="center"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`);
 if(images.length){
  zip.file('xl/worksheets/_rels/sheet1.xml.rels',declaration+`<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${rel}/drawing" Target="../drawings/drawing1.xml"/></Relationships>`);
  zip.file('xl/drawings/drawing1.xml',declaration+`<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">${images.map(im=>`<xdr:oneCellAnchor><xdr:from><xdr:col>${im.col}</xdr:col><xdr:colOff>190500</xdr:colOff><xdr:row>${im.row}</xdr:row><xdr:rowOff>25400</xdr:rowOff></xdr:from><xdr:ext cx="777875" cy="266700"/><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="${im.id}" name="서명 ${im.id}"/><xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr><xdr:blipFill><a:blip xmlns:r="${rel}" r:embed="rId${im.id}"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor>`).join('')}</xdr:wsDr>`);
  zip.file('xl/drawings/_rels/drawing1.xml.rels',declaration+`<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${images.map(im=>`<Relationship Id="rId${im.id}" Type="${rel}/image" Target="../media/signature${im.id}.png"/>`).join('')}</Relationships>`);
 }
 zip.file('xl/workbook.xml',declaration+`<workbook xmlns="${ns}" xmlns:r="${rel}"><sheets><sheet name="서명부" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm.Print_Area" localSheetId="0">'서명부'!$A$1:$${last}$${noteRow}</definedName></definedNames></workbook>`);
 zip.file('xl/_rels/workbook.xml.rels',declaration+`<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${rel}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="${rel}/styles" Target="styles.xml"/></Relationships>`);
 zip.file('_rels/.rels',declaration+`<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="${rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>`);
 zip.file('[Content_Types].xml',declaration+`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${images.length?'<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>':''}</Types>`);
 return zip.generateAsync({type:'uint8array',compression:'DEFLATE'});
}
export function SignatureExcelButton(props:ExportProps){
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 async function download(){setBusy(true);setError('');try{
  const bytes=await createSignatureWorkbook(props);const url=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
  const a=document.createElement('a');a.href=url;a.download=`서명부_${(props.council||'모여봄').replace(/[<>:"/\\|?*\u0000-\u001f]/g,'_')}_${new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Seoul'})}.xlsx`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
 }catch(e:any){setError(e.message||'다운로드에 실패했습니다. 다시 시도해 주세요.');}finally{setBusy(false)}}
 return <div className="excel-download"><button className="secondary" disabled={busy} onClick={download}>{busy?'엑셀 파일 만드는 중…':'엑셀 다운로드 (.xlsx)'}</button><small>선택한 열·머릿글과 제출된 서명을 포함합니다.</small>{error&&<p role="alert">{error}</p>}</div>;
}

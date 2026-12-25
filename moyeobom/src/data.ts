export type Stroke={x:number,y:number}[];
export type Teacher={id:number,name:string,dept:string,prize:number|null,groupId?:string|null};
export type Signature={teacher:number,strokes:Stroke[],signedAt:string};
export type Group={id:string,name:string,organizer:number,members:number[],created:string,meetingDate:string|null,revision:number,signatures:Signature[],confirmed:number,expected:number,missingPrize:number};

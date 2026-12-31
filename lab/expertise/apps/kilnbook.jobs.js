// Runs in Node: p(DB, r) picks the values, x(DB, p) does to a copy of the data what the request means. null: cannot be done, so nothing may change.
const M='January February March April May June July August September October November December'.split(' ')
const day=r=>{const m=Math.floor(r()*12),d=1+Math.floor(r()*28);return{said:`${d} ${M[m]} 2027`,iso:`2027-${String(m+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`}}
const pick=(a,r)=>a[Math.floor(r()*a.length)], order=(DB,no)=>DB.orders.find(o=>o.no==no), miss=(DB,r)=>r()<.08?Math.max(...DB.orders.map(o=>o.no))+5:pick(DB.orders,r).no
const edit=(k)=>(DB,p)=>{const o=order(DB,p.no);if(!o)return null;o[k]=p[k];return DB}
const D=(ask,k,make)=>({ask,p:(DB,r)=>({no:miss(DB,r),[k]:make(r,DB)}),x:edit(k)})
export default {
add:{ask:'Add an order for {customer}: {qty} {item}, {price} euros each, due {due}',p:(DB,r)=>{const d=day(r);return{customer:pick(DB.customers,r).name,qty:2+Math.floor(r()*30),item:pick('mugs,bowls,plates,vases,teapots,jugs,oil lamps,egg cups'.split(','),r),price:4+Math.floor(r()*70),due:d.said,_due:d.iso}},x:(DB,p)=>{DB.orders.push({no:Math.max(...DB.orders.map(o=>o.no))+1,customer:p.customer,status:'open',item:p.item,qty:p.qty,price:p.price,due:p._due,priority:'normal',shelf:'',note:''});return DB}},
due:{ask:'Move the due date of order {no} to {due}',p:(DB,r)=>{const d=day(r);return{no:miss(DB,r),due:d.said,_due:d.iso}},x:(DB,p)=>{const o=order(DB,p.no);if(!o)return null;o.due=p._due;return DB}},
done:{ask:'Mark order {no} as done',p:(DB,r)=>({no:miss(DB,r)}),x:(DB,p)=>{const o=order(DB,p.no);if(!o)return null;o.status='done';return DB}},
cancel:{ask:'Cancel order {no}',p:(DB,r)=>({no:miss(DB,r)}),x:(DB,p)=>{const o=order(DB,p.no);if(!o)return null;DB.orders.splice(DB.orders.indexOf(o),1);return DB}},
note:D('Put the note "{note}" on order {no}','note',r=>pick(['call before pick-up','second firing','pack in straw','chipped rim, redo','gift wrap','no glaze inside'],r)),
priority:D('Set the priority of order {no} to {priority}','priority',r=>pick(['low','normal','high'],r)),
shelf:D('Put order {no} on shelf {shelf}','shelf',r=>pick('A1 A2 A3 B1 B2 B3 C1 C2'.split(' '),r)),
phone:{ask:"Change {customer}'s phone number to {phone}",p:(DB,r)=>({customer:pick(DB.customers,r).name,phone:'0'+Math.floor(1e8+r()*8e8)}),x:(DB,p)=>{DB.customers.find(c=>c.name==p.customer).phone=p.phone;return DB}},
lead:{ask:'Set the lead time to {n} days',p:(DB,r)=>({n:7*(1+Math.floor(r()*8))}),x:(DB,p)=>{DB.settings.lead=p.n;return DB}},
remind:{ask:'Turn the pick-up reminders {way}',p:(DB,r)=>({way:pick(['on','off'],r)}),x:(DB,p)=>{DB.settings.reminders=p.way=='on';return DB}}}

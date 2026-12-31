const speciesList=["Peregrine","Goshawk","Kestrel","Saker","Harris","Merlin","Lanner"];
const rationList=["chick","quail","rat","pigeon"];
const statusList=["manned","in moult","flying fit","resting","hooded"];
const firstNames=["Ann","Cedric","Marta","Annabel","Piotr","Sable","Wren","Tam","Ines","Rowan","Gus","Blythe","Hollis","Fen","Isolde","Bram"];
const lastNames=["Lee","Leeds","Vane","Vaines","Hood","Hooden","Marsh","Marsch","Quill","Quiller","Tern","Ternley","Gorse","Falkirk"];
const birdNames=["Nimbus","Talon","Sorrel","Brine","Kestrel","Obsidian","Meadow","Rook","Slate","Tindra","Vetch","Iris","Cobble","Fennel","Storm"];
const mewsNames=["Aldergate Mews","Thornfield Mews","Kestrel House","The Old Weathering","Falconer's Rest","Highperch Mews"];
const weatherOrders=["keep dry","fly before noon","rest all in high wind","double rations in frost","hood at dusk","no casting in rain"];

function pick(r,arr){return arr[(r()*arr.length)|0]}
function pickBird(DB,r){return DB.birds.length?DB.birds[(r()*DB.birds.length)|0]:null}
function keeperName(r){return pick(r,firstNames)+" "+pick(r,lastNames)}
function isoDate(r){return "2024-0"+(1+((r()*9)|0))+"-"+(10+((r()*18)|0))}

export default {
 admitBird:{
  ask:"Please admit a new {species} named {name}, weighing about {weight} grams, in the care of {keeper}.",
  p:(DB,r)=>({name:pick(r,birdNames),species:pick(r,speciesList),weight:400+((r()*900)|0),keeper:keeperName(r)}),
  x:(DB,p)=>{
   DB.birds.push({id:DB.nextId++,name:p.name,species:p.species,weight:parseInt(p.weight)||500,status:"hooded",keeper:p.keeper||"unassigned"});
   DB.tab=0;
   return DB;
  }
 },
 logFeed:{
  ask:"Log a feed: {bird} had {grams} grams of {ration} on {date}.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:pick(r,birdNames),date:isoDate(r),ration:pick(r,rationList),grams:30+((r()*120)|0)};
  },
  x:(DB,p)=>{
   DB.feeds.unshift({id:DB.nextId++,bird:p.bird,date:p.date||"undated",ration:p.ration,grams:parseInt(p.grams)||50});
   DB.tab=1;
   return DB;
  }
 },
 weighBird:{
  ask:"Update {bird}'s weight to {weight} grams in the ledger.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:"",weight:400+((r()*900)|0)};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   b.weight=parseInt(p.weight)||b.weight;
   DB.tab=0;
   return DB;
  }
 },
 reassignKeeper:{
  ask:"Put {bird} in the care of {keeper} from now on.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:"",keeper:keeperName(r)};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   b.keeper=p.keeper;
   DB.tab=0;
   return DB;
  }
 },
 renameBird:{
  ask:"Rename {bird} to {name} in the ledger.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:"",name:pick(r,birdNames)};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   b.name=p.name;
   DB.tab=0;
   return DB;
  }
 },
 setStatus:{
  ask:"Mark {bird} as {status}.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:"",status:pick(r,statusList)};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   b.status=p.status;
   DB.tab=0;
   return DB;
  }
 },
 removeBird:{
  ask:"Remove {bird} from the mews for good.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:""};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   DB.birds=DB.birds.filter(x=>x.id!=b.id);
   DB.tab=0;
   return DB;
  }
 },
 pressFly:{
  ask:"Press the fly or ground button for {bird}.",
  p:(DB,r)=>{
   const b=pickBird(DB,r);
   return {bird:b?b.name:""};
  },
  x:(DB,p)=>{
   const b=DB.birds.find(x=>x.name==p.bird);
   if(!b)return null;
   b.status=b.status=="flying fit"?"resting":"flying fit";
   DB.tab=0;
   return DB;
  }
 },
 setWeatherOrder:{
  ask:"Change the weather standing order to \"{weather}\" in the settings.",
  p:(DB,r)=>({weather:pick(r,weatherOrders)}),
  x:(DB,p)=>{
   DB.settings.weather=p.weather;
   DB.tab=2;
   return DB;
  }
 },
 switchTab:{
  ask:"Switch over to the {tab} tab.",
  p:(DB,r)=>{
   const names=["Birds","Feeding Log","Settings"];
   const i=(r()*3)|0;
   return {tab:names[i],_i:i};
  },
  x:(DB,p)=>{
   DB.tab=p._i;
   return DB;
  }
 }
};

// Execute the actual page's refresh script using a DOM stub and supplied /state.
// No serial, browser, network or timer activity. This tests presentation logic.
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(process.argv[2],'utf8'),state=JSON.parse(fs.readFileSync(0,'utf8'));
const element=()=>({textContent:'',value:'',disabled:false,classList:{toggle(){}},append(){},replaceChildren(){}});
const nodes=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],element()]));
const requests=[];
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{
 document:{getElementById:id=>nodes[id],createElement:element},
 fetch:async(path,options)=>{if(options?.method && options.method!=='GET')throw Error('Unexpected write request');requests.push(path);return {ok:true,json:async()=>state};},
 setInterval(){},confirm(){throw Error('Unexpected UI action');}
},{timeout:1000});
setImmediate(()=>process.stdout.write(JSON.stringify({...Object.fromEntries(Object.entries(nodes).map(([id,e])=>[id,e.textContent])),requests})));

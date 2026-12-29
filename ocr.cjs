const {createWorker}=require('./runtime/vision/node_modules/tesseract.js')
const folder=require('node:path').join(__dirname,'runtime','languages')
const readline=require('node:readline')
async function run(){
 const worker=await createWorker(['eng','ara'],1,{langPath:folder,cacheMethod:'none',gzip:true})
 try{
   const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity})
   for await(const line of input){
     try{
       const {path,mode}=JSON.parse(line)
       await worker.setParameters({tessedit_pageseg_mode:String(mode)})
       const {data}=await worker.recognize(path,{}, {tsv:true})
       console.log(JSON.stringify({tsv:data.tsv,text:data.text,confidence:data.confidence}))
     }catch(e){console.log(JSON.stringify({error:'ocr'}))}
   }
 }finally{await worker.terminate()}
}
run().catch(()=>process.exit(1))

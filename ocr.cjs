const {createWorker}=require('./runtime/vision/node_modules/tesseract.js');
const folder=require('node:path').join(__dirname,'runtime','languages');
async function scan(){
 const worker=await createWorker(['eng','ara'],1,{langPath:folder,cacheMethod:'none',gzip:true});
 try{
   await worker.setParameters({tessedit_pageseg_mode:'6'});
   const {data}=await worker.recognize(process.argv[2],{}, {tsv:true});
   process.stdout.write(data.tsv);
 }finally{await worker.terminate()}
}
scan().catch(e=>{console.error(e.message);process.exitCode=1});


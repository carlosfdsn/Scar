import {spawn} from 'node:child_process';
import {findPython} from '../src/python.js';
const python=await findPython();
const child=spawn(python,['-m','unittest','discover','-s','tests','-v'],{stdio:'inherit',windowsHide:true,env:{...process.env,PYTHONUTF8:'1',PYTHONDONTWRITEBYTECODE:'1'}});
child.on('exit',code=>{process.exitCode=code??1;});
child.on('error',error=>{console.error(error);process.exitCode=1;});

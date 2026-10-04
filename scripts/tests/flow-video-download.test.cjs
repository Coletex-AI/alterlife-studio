const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source=fs.readFileSync(path.resolve(__dirname,'../../extensao/alterlife-flow/sidepanel/sidepanel.js'),'utf8');
function load(name,deps){
 const start=source.indexOf(`  async function ${name}(`);
 const end=source.indexOf(name==='baixarPacote'?'\n  // ── inicialização':'\n  /**',start);
 assert.ok(start>=0 && end>start);
 return new Function(...Object.keys(deps),source.slice(start,end)+`;return ${name};`)(...Object.values(deps));
}
test('histórico de vídeo conferido segue para baixar mesmo se botão ainda não estiver habilitado',async()=>{
 const estado={conectado:true};let readCount=0,downloadCount=0,waitCount=0;
 const openModes=[];
 const deps={estado, ESPERA_VIDEO_MS:900000,ESPERA_PACOTE_MS:360000,MAX_FALHAS_LEITURA:3,PROCURA_MS:1000,
  situacao:()=>{},registrar:()=>{},mostrarTarefa:()=>{},batimento:async()=>{},eventoPacote:async()=>{},
  naAba:async()=>({ok:true,grade_visivel:true,novos:[{key:'video',carregado:true}],carregados:['video'],em_progresso:0}),
  detalhesDoBloco:async(_flow,_key,keepOpen)=>{readCount++;openModes.push(keepOpen);return {ok:true,midia:'video',baixar_disponivel:false,history_text:'pedido',history_ref_count:2};},
  relatar:async(_task,report)=>({decision:report.done?'download':'wait',keys:['video']}),
  espera:async()=>{if(++waitCount===5)estado.conectado=false;},
  baixarPacote:async()=>{downloadCount++;},
 };
 await load('procurarPacote',deps)({flow_project:'p',baseline:[],accepted:true,media:'video',expected:{count:1},file_prefix:'B07'}, {projeto:'p'});
 assert.equal(downloadCount,1);assert.equal(readCount,1);assert.deepEqual(openModes,[true]);
});
test('leitura válida de vídeo mantém o editor aberto; falha volta à grade',async()=>{
 const messages=[];
 const loadDetails=(ok)=>load('detalhesDoBloco',{naAba:async(_tab,msg)=>{messages.push(msg.type);return {ok};}});
 await loadDetails(true)({aba:1},'video',true);
 assert.deepEqual(messages,['AL_DIR_DETAILS']);
 messages.length=0;
 await loadDetails(false)({aba:1},'video',true);
 assert.deepEqual(messages,['AL_DIR_DETAILS','AL_DIR_BACK']);
});
test('imagem mantém o retorno à grade após ler o histórico',async()=>{
 const messages=[];
 await load('detalhesDoBloco',{naAba:async(_tab,msg)=>{messages.push(msg.type);return {ok:true};}})({aba:1},'image');
 assert.deepEqual(messages,['AL_DIR_DETAILS','AL_DIR_BACK']);
});
test('falha no download de vídeo registra motivo e encerra sem reenviar',async()=>{
 const events=[];let downloads=0,finishes=0;
 const deps={registrar:()=>{},mostrarTarefa:()=>{},eventoPacote:async(_task,state,extra)=>events.push({state,...extra}),
  baixarVideoPeloMenu:async()=>{downloads++;return {ok:false,error:'720p indisponível'};},
  detalhesDoBloco:async()=>{throw Error('histórico já conferido');},
  chamar:async()=>{finishes++;return {state:'uncertain'};},chrome:{runtime:{sendMessage:()=>{throw Error('não deve gerar nem buscar imagem');}}}
 };
 await load('baixarPacote',deps)({file_prefix:'B07'}, {},{keys:['video']},{video:{ok:true,midia:'video',url:null}});
 assert.equal(downloads,1);assert.equal(finishes,0);assert.equal(events.length,1);
 assert.equal(events[0].state,'uncertain');assert.match(events[0].message,/720p indisponível/);
});
test('captura é armada antes do clique, espera o arquivo e só então volta à grade',async()=>{
 const messages=[];
 const fn=load('baixarVideoPeloMenu',{
  chrome:{runtime:{sendMessage:async(msg)=>{messages.push(msg.type);return msg.type==='AL_DOWNLOAD_WAIT'?{ok:true,arquivo:'C:/Users/teste/Downloads/video.mp4'}:{ok:true};}}},
  naAba:async(_tab,msg)=>{messages.push(msg.type);return {ok:true};},
 });
 const result=await fn({aba:1},'video');
 assert.deepEqual(messages,['AL_DOWNLOAD_ARM','AL_DIR_DOWNLOAD_VIDEO','AL_DOWNLOAD_WAIT','AL_DIR_BACK']);
 assert.match(result.arquivo,/video\.mp4$/);
});
test('vídeo baixado é entregue à tentativa conferida antes de concluir',async()=>{
 const calls=[];
 const fn=load('baixarPacote',{
  registrar:()=>{},mostrarTarefa:()=>{},
  baixarVideoPeloMenu:async()=>({ok:true,arquivo:'C:/Users/teste/Downloads/video.mp4'}),
  chamar:async(url,body)=>{calls.push({url,body});return url.endsWith('/concluir')?{state:'done'}:{file_name:'B07.mp4',width:720,height:1280,sha256:'1234567890abc'};},
 });
 await fn({file_prefix:'B07',attempt_id:'tentativa'}, {},{keys:['video']},{video:{ok:true,midia:'video',url:null}});
 assert.equal(calls.length,2);
 assert.equal(calls[0].url,'/api/ponte/pacotes/tentativas/tentativa/arquivo-baixado');
 assert.equal(calls[0].body.json.option,'video');
 assert.ok(calls[1].url.endsWith('/concluir'));
});
test('vários candidatos de vídeo são lidos na grade antes de abrir o escolhido para download',async()=>{
 const openModes=[],reports=[],messages=[];
 const deps={estado:{conectado:true}, ESPERA_VIDEO_MS:900000,ESPERA_PACOTE_MS:360000,MAX_FALHAS_LEITURA:3,PROCURA_MS:1000,
  situacao:()=>{},registrar:()=>{},mostrarTarefa:()=>{},batimento:async()=>{},eventoPacote:async()=>{},
  naAba:async(_tab,msg)=>{messages.push(msg);return {ok:true,grade_visivel:true,novos:[{key:'antigo'},{key:'novo'},{key:'outro-processando'}],carregados:['antigo','novo'],em_progresso:1};},
  detalhesDoBloco:async(_flow,key,keepOpen)=>{openModes.push(keepOpen);return {ok:true,midia:'video',history_text:key};},
  relatar:async(_task,report)=>{reports.push(report);return {decision:'download',keys:['novo']};},
  espera:async()=>{throw Error('não esperar outro vídeo para conferir o já carregado');},
  baixarPacote:async(_task,_flow,decision)=>assert.deepEqual(decision.keys,['novo']),
 };
 await load('procurarPacote',deps)({flow_project:'p',baseline:[],accepted:true,media:'video',expected:{count:1},file_prefix:'B07'}, {projeto:'p'});
 assert.deepEqual(openModes,[false,false]);
 assert.equal(messages[0].media,'video');assert.equal(reports[0].done,true);
});
test('resultado recusado devolve a aba à grade em vez de deixar a escuta procurando caixa no editor',async()=>{
 const messages=[];
 const deps={estado:{conectado:true},ESPERA_VIDEO_MS:900000,ESPERA_PACOTE_MS:360000,MAX_FALHAS_LEITURA:3,PROCURA_MS:1000,
  situacao:()=>{},registrar:()=>{},mostrarTarefa:()=>{},batimento:async()=>{},eventoPacote:async()=>{},
  naAba:async(_tab,msg)=>{messages.push(msg.type);return {ok:true,grade_visivel:true,novos:[{key:'video'}],carregados:['video'],em_progresso:0};},
  detalhesDoBloco:async()=>({ok:true,midia:'video',history_ref_count:0}),
  relatar:async()=>({decision:'uncertain',message:'anexos não conferem'}),
 };
 await load('procurarPacote',deps)({flow_project:'p',baseline:[],accepted:true,media:'video',expected:{count:1},file_prefix:'B07'},{projeto:'p'});
 assert.equal(messages.at(-1),'AL_DIR_BACK');
});
test('aba parada no editor de uma mídia: a procura volta sozinha à grade, sem esperar a pessoa',async()=>{
 const messages=[];let leituras=0;
 const deps={estado:{conectado:true},ESPERA_VIDEO_MS:900000,ESPERA_PACOTE_MS:360000,MAX_FALHAS_LEITURA:3,MAX_VOLTAS_GRADE:3,PROCURA_MS:1000,
  situacao:()=>{throw Error('não pedir à pessoa para voltar à grade');},registrar:()=>{},mostrarTarefa:()=>{},batimento:async()=>{},eventoPacote:async()=>{},
  naAba:async(_tab,msg)=>{messages.push(msg.type);
   if(msg.type==='AL_DIR_BACK')return {ok:true};
   return ++leituras===1?{ok:true,grade_visivel:false,no_editor:true,novos:[],carregados:[],em_progresso:0}
    :{ok:true,grade_visivel:true,no_editor:false,novos:[{key:'video'}],carregados:['video'],em_progresso:0};},
  detalhesDoBloco:async()=>({ok:true,midia:'video',history_ref_count:2}),
  relatar:async()=>({decision:'download',keys:['video']}),
  baixarPacote:async()=>{},
 };
 await load('procurarPacote',deps)({flow_project:'p',baseline:[],accepted:true,media:'video',expected:{count:1},file_prefix:'B07'},{projeto:'p'});
 assert.deepEqual(messages.slice(0,3),['AL_DIR_RESULTS','AL_DIR_BACK','AL_DIR_RESULTS']);
});

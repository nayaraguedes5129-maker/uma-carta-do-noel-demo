const offer = {
  price: 990,
  extras: [
    ['segundo', 'Recado para outra criança', 490, 'Adicione um segundo nome ao pedido.'],
    ['terceiro', 'Recado para mais uma criança', 490, 'Adicione um terceiro nome ao pedido.'],
    ['colorir', 'Caderno de Natal para colorir', 299, 'Capinha com nome e desenhos para imprimir.'],
    ['carta', 'Cartinha do Noel', 299, 'Uma carta com o nome e uma conquista do ano.'],
    ['compartilhar', 'Compartilhar no WhatsApp', 299, 'Abra o compartilhamento do arquivo pelo celular.'],
    ['historia', 'Uma aventura de Natal', 299, 'Uma história ilustrada com a criança como protagonista.']
  ]
};
const brl = value => new Intl.NumberFormat('pt-BR', {style:'currency', currency:'BRL'}).format(value / 100);
const get = id => document.getElementById(id);
const stage = get('stage');
const progress = get('progress');
const status = get('status');
const data = {};
let step = 0;
const names = /^[\p{L}\p{M} ’'-]{1,36}$/u;

const questions = [
  {key:'nome', title:'Quem vai receber a surpresa?', intro:'O primeiro nome vai aparecer no recado.', type:'name'},
  {key:'remetente', title:'Quem escreveu a cartinha?', options:['Mamãe','Papai','Mamãe e papai','Vovó','Vovô','A família toda','Outra pessoa']},
  {key:'idade', title:'Quantos anos a criança tem?', options:[...Array.from({length:12}, (_,i) => String(i+1)), '13 ou mais']},
  {key:'conquistas', title:'O que vamos celebrar deste ano?', intro:'Escolha até duas conquistas.', max:2, options:['Aprendeu a ler','Ajudou em casa','Cuidou dos irmãos','Fez novos amigos','Foi gentil','Se dedicou na escola','Experimentou algo novo','Dividiu os brinquedos']},
  {key:'revelar', title:'O Noel pode falar do presente?', options:['Pode mencionar','Prefiro surpresa']},
  {key:'presente', title:'O que entrou na lista de desejos?', options:['Bicicleta','Boneca','Jogo','Livro','Kit de desenho','Brinquedo','Outro presente']},
  {key:'incentivos', title:'Que incentivo fica para o próximo ano?', intro:'Escolha até três mensagens.', max:3, options:['Continue sendo gentil','Acredite em você','Ajude sua família','Cuide dos amigos','Explore coisas novas','Divirta-se aprendendo']},
  {key:'foto', title:'Quer colocar uma foto na cartinha?', intro:'Opcional. A imagem fica nesta aba.', type:'photo'}
];

function element(tag, text, attrs = {}) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  Object.assign(node, attrs);
  return node;
}

function buttons(...buttons) {
  const row = element('div', '', {className:'actions'});
  row.append(...buttons);
  return row;
}

function action(text, fn, className = '') {
  const button = element('button', text, {type:'button', className});
  button.onclick = fn;
  return button;
}

function screen(title, number = '') {
  status.textContent = '';
  progress.textContent = number;
  const facts = [data.nome, data.idade && data.idade + ' anos', data.remetente].filter(Boolean);
  get('summary').textContent = facts.join(' · ');
  const heading = element('h3', title, {className:'step-heading', tabIndex:-1});
  stage.replaceChildren(heading);
  return heading;
}

function go(index, focus = true) {
  step = index;
  const question = questions[step];
  const heading = screen(question.title, 'Etapa ' + (step + 1) + ' de ' + questions.length);
  if (question.intro) stage.append(element('p', question.intro));
  const form = element('form');
  let input;
  if (question.options) {
    const group = element('div', '', {className:'choice-grid'});
    for (const value of question.options) {
      const choice = element('input', '', {type:question.max ? 'checkbox' : 'radio', name:question.key, value});
      choice.checked = question.max ? (data[question.key] || []).includes(value) : data[question.key] === value;
      const label = element('label');
      label.append(choice, element('span', value));
      group.append(label);
      choice.onchange = () => {
        if (question.max && new FormData(form).getAll(question.key).length > question.max) {
          choice.checked = false;
          status.textContent = 'Escolha até ' + question.max + ' opções.';
        } else status.textContent = '';
      };
    }
    form.append(group);
  } else {
    input = element('input', '', {id:'answer', name:question.key, type:question.type === 'photo' ? 'file' : 'text'});
    const label = element('label', question.type === 'photo' ? 'Escolher uma foto' : 'Primeiro nome', {htmlFor:'answer'});
    if (question.type === 'photo') input.accept = 'image/png,image/jpeg,image/webp';
    else Object.assign(input, {value:data.nome || '', maxLength:36, required:true, placeholder:'Ex.: Luna'});
    form.append(label, input);
    if (question.type === 'photo' && data.foto) form.append(element('p', 'Foto escolhida.'));
  }
  const next = element('button', 'Continuar', {type:'submit'});
  const controls = buttons(next);
  if (step) controls.append(action('Voltar', () => go(step === 6 && data.revelar === 'Prefiro surpresa' ? 4 : step - 1), 'secondary'));
  if (question.max || question.type === 'photo') controls.append(action('Pular', () => {
    delete data[question.key];
    advance();
  }, 'secondary'));
  form.append(controls);
  stage.append(form);
  form.onsubmit = async event => {
    event.preventDefault();
    if (question.type === 'photo') {
      const file = input.files[0];
      if (file) {
        if (file.size > 8 * 1024 * 1024) { status.textContent = 'Escolha uma imagem de até 8 MB.'; return; }
        next.disabled = true;
        const url = URL.createObjectURL(file);
        try {
          const image = new Image();
          image.src = url;
          await image.decode();
          data.foto = image;
        } catch {
          status.textContent = 'Essa imagem não abriu. Escolha outra ou pule a etapa.';
          return;
        } finally {
          URL.revokeObjectURL(url);
          next.disabled = false;
        }
      }
    } else {
      const fields = new FormData(form);
      const value = question.max ? fields.getAll(question.key) : fields.get(question.key)?.trim().normalize('NFC');
      if (question.type === 'name' && !(names.test(value || '') && /\p{L}/u.test(value))) {
        status.textContent = 'Digite um nome com letras, espaços ou hífen.';
        return;
      }
      if (!question.max && !value) { status.textContent = 'Escolha uma opção para continuar.'; return; }
      data[question.key] = value;
    }
    advance();
  };
  if (focus) heading.focus();
}

function advance() {
  if (step === 0) {
    screen(data.nome + ', tem cartinha chegando!').focus();
    stage.append(element('p', 'O Noel já sabe para quem vai a surpresa.'), buttons(action('Continuar', () => go(1))));
  } else if (step === 3 && data.conquistas?.length) {
    screen('O Noel anotou as conquistas!').focus();
    stage.append(element('p', data.conquistas.join(' · ')), buttons(action('Continuar', () => go(4)), action('Voltar', () => go(3), 'secondary')));
  } else if (step === 4 && data.revelar === 'Prefiro surpresa') {
    delete data.presente;
    go(6);
  } else if (step === 7) {
    screen('Uma lembrança para ' + data.nome).focus();
    const card = element('div', '', {className:'certificate'});
    card.append(element('p','Uma Carta do Noel'), element('h2','Certificado de Conquista'), element('strong',data.nome), element('p', data.conquistas?.join(' · ') || 'Por todo o carinho que espalhou neste ano.'));
    stage.append(card, buttons(action('Ver a prévia', preview), action('Voltar', () => go(7),'secondary')));
  } else go(step + 1);
}

function scenes(child) {
  const {nome, idade, remetente, conquistas, incentivos, presente, foto} = child;
  return [
    ['Cartinha de Natal', 'Olá, ' + nome + '!', remetente ? 'Recebi uma cartinha de ' + remetente + ' para você.' : 'Chegou uma cartinha para você.'],
    ['Livro do Noel', nome, idade ? 'Idade: ' + idade : 'Uma página especial para você.', foto],
    ['O que vamos celebrar', 'Que orgulho!', conquistas?.join(' • ') || 'Que bom ter você nesta história.'],
    ['Lista de desejos', presente ? 'Eu li o seu pedido' : 'Tem surpresa por aqui', presente || 'O presente vai ficar em segredo.'],
    ['Para o próximo ano', 'Feliz Natal, ' + nome + '!', incentivos?.join(' • ') || 'Um abraço cheio de carinho.']
  ];
}

function drawCard(canvas, scene, time = 1) {
  const ctx = canvas.getContext('2d');
  const [label, headline, body, photo] = scene;
  const {width:w, height:h} = canvas;
  ctx.fillStyle = '#102e29';
  ctx.fillRect(0,0,w,h);
  ctx.fillStyle = '#ebc180';
  for (let i=0;i<34;i++) {
    const x=(i*97)%w;
    const y=(i*137+time*(9+i%4))%h;
    ctx.beginPath(); ctx.arc(x,y,1+i%3,0,Math.PI*2); ctx.fill();
  }
  ctx.fillStyle = '#fff8e9';
  ctx.fillRect(w*.09,h*.19,w*.82,h*.64);
  ctx.strokeStyle='#b68649';
  ctx.strokeRect(w*.11,h*.205,w*.78,h*.61);
  ctx.textAlign='center';
  ctx.fillStyle='#a33c47';
  ctx.font='20px Georgia';
  ctx.fillText(label,w/2,h*.28,w*.69);
  ctx.fillStyle='#173530';
  ctx.font='bold 35px Georgia';
  ctx.fillText(headline,w/2,h*.39,w*.70);
  ctx.font='18px Georgia';
  const words=body.split(' ');
  const lines=[''];
  for (const word of words) {
    const j=lines.length-1;
    const line=[lines[j],word].filter(Boolean).join(' ');
    if (ctx.measureText(line).width>w*.64 && lines[j]) lines.push(word);
    else lines[j]=line;
  }
  lines.forEach((line,i)=>ctx.fillText(line,w/2,h*.47+i*23,w*.68));
  if (photo) {
    const ratio=Math.min(w*.25/photo.width,h*.19/photo.height);
    const ww=photo.width*ratio,hh=photo.height*ratio;
    ctx.drawImage(photo,(w-ww)/2,h*.55,ww,hh);
  }
  ctx.fillStyle='#ebc180';
  ctx.font='17px Georgia';
  ctx.fillText('Uma Carta do Noel',w/2,h*.9);
}

function listen(text) {
  if (!('speechSynthesis' in window)) { status.textContent='A voz de leitura não está disponível neste navegador.'; return; }
  speechSynthesis.cancel();
  const utterance=new SpeechSynthesisUtterance(text);
  utterance.lang='pt-BR';
  utterance.rate=.88;
  speechSynthesis.speak(utterance);
}

function preview() {
  screen('Prévia do recado de ' + data.nome).focus();
  const sequence = scenes(data);
  let current = 0;
  const canvas = element('canvas', '', {id:'preview-canvas', width:360, height:640});
  const caption = element('p', '', {className:'preview'});
  caption.setAttribute('aria-live', 'polite');
  const previous = action('Cena anterior', () => show(current - 1), 'secondary');
  const next = action('Próxima cena', () => show(current + 1), 'secondary');

  function show(index) {
    current = index;
    const [label, title, text] = sequence[index];
    caption.textContent = (index + 1) + ' de ' + sequence.length + ' · ' + label + '. ' + title + ' ' + text;
    canvas.setAttribute('aria-hidden', 'true');
    drawCard(canvas, sequence[index]);
    previous.hidden = index === 0;
    next.hidden = index === sequence.length - 1;
    if (previous.hidden && document.activeElement === previous) next.focus();
    if (next.hidden && document.activeElement === next) previous.focus();
  }

  stage.append(canvas, caption, buttons(previous, next,
    action('Ouvir esta cena', () => listen(sequence[current].slice(1, 3).join(' ')), 'secondary')),
    buttons(action('Continuar para o pedido', checkout), action('Editar respostas', () => go(0), 'secondary')));
  show(0);
}

function checkout() {
  if ('speechSynthesis' in window) speechSynthesis.cancel();
  screen('Seu pedido').focus();
  stage.append(element('p','Recado e certificado de ' + data.nome + ' · ' + brl(offer.price)),
    element('p','Pagamento desativado. Use dados fictícios para simular.'));
  const form=element('form'), list=element('div','',{className:'bump-list'}), total=element('strong');
  for (const [key,label,price,description] of offer.extras) {
    const box=element('input','',{type:'checkbox',name:'extra',value:key,checked:data.extras?.includes(key)||false});
    const copy=element('span',label+' · '+brl(price));
    copy.append(element('small',description));
    const labelNode=element('label','',{className:'bump'});
    labelNode.append(box,copy);
    list.append(labelNode);
    if (['segundo','terceiro'].includes(key)) {
      const field=element('input','',{name:key,maxLength:36,placeholder:'Primeiro nome da criança',value:data[key]||'',hidden:!box.checked,disabled:!box.checked,required:true});
      field.setAttribute('aria-label','Nome para '+label.toLowerCase());
      box.onchange=()=>{field.hidden=field.disabled=!box.checked;};
      list.append(field);
    }
  }
  const update=()=>{
    const extras=new FormData(form).getAll('extra');
    total.textContent='Total demonstrativo '+brl(offer.price+offer.extras.filter(([key])=>extras.includes(key)).reduce((sum,item)=>sum+item[2],0));
  };
  form.append(list,total, buttons(element('button','Simular pedido',{type:'submit'}),action('Voltar à prévia',preview,'secondary')));
  function saveChoices() {
    const values = new FormData(form);
    data.extras = values.getAll('extra');
    for (const key of ['segundo', 'terceiro']) {
      data[key] = (values.get(key) || '').trim().normalize('NFC');
    }
  }
  form.addEventListener('input', saveChoices);
  form.addEventListener('change', () => {
    saveChoices();
    update();
  });
  form.onsubmit=event=>{
    event.preventDefault();
    saveChoices();
    for (const key of ['segundo','terceiro']) {
      if (!data.extras.includes(key)) continue;
      const name=data[key];
      if (!names.test(name)||!/\p{L}/u.test(name)) {status.textContent='Confira o primeiro nome dos recados adicionais.';return;}
    }
    delivery();
  };
  stage.append(form);
  update();
}

function download(blob, filename) {
  const url=URL.createObjectURL(blob);
  const link=element('a','',{href:url,download:filename});
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}

async function video(child, button, share = false) {
  if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) {
    status.textContent='Para gerar o vídeo, abra esta demonstração em um Chrome ou Edge atualizado.';
    return;
  }
  stage.querySelectorAll('button').forEach(item=>item.disabled=true);
  const canvas=element('canvas','',{width:360,height:640});
  const sequence=scenes(child);
  const chunks=[];
  let stream;
  let timer;
  try {
    drawCard(canvas,sequence[0],0);
    stream=canvas.captureStream(24);
    const formats=['video/mp4','video/webm;codecs=vp9','video/webm'];
    const mimeType=formats.find(type=>MediaRecorder.isTypeSupported(type));
    const recorder=new MediaRecorder(stream,mimeType?{mimeType}:{});
    const ready=new Promise((resolve,reject)=>{
      recorder.ondataavailable=event=>{if(event.data.size)chunks.push(event.data);};
      recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType}));
      recorder.onerror=reject;
    });
    status.textContent='Montando as cenas de '+child.nome+'… Isto leva cerca de 15 segundos.';
    recorder.start();
    const start=performance.now();
    timer=setInterval(()=>{
      const seconds=(performance.now()-start)/1000;
      if (seconds>=sequence.length*3) {clearInterval(timer);recorder.stop();}
      else drawCard(canvas,sequence[Math.floor(seconds/3)],seconds);
    },1000/24);
    const blob=await ready;
    const ext=blob.type.includes('mp4')?'mp4':'webm';
    const filename='recado-do-noel.'+ext;
    const file=new File([blob],filename,{type:blob.type});
    if (share && navigator.canShare?.({files:[file]})) {
      status.replaceChildren(action('Abrir compartilhamento',()=>navigator.share({files:[file], title:'Uma Carta do Noel'}).catch(error=>{
        if(error.name!=='AbortError')download(blob,filename);
      })));
    } else {
      download(blob,filename);
      status.textContent=share?'Vídeo baixado. Você pode anexar o arquivo no WhatsApp.':'Vídeo pronto para baixar.';
    }
  } catch {
    status.textContent='A gravação falhou. Tente novamente com esta aba aberta.';
  } finally {
    clearInterval(timer);
    stream?.getTracks().forEach(track=>track.stop());
    stage.querySelectorAll('button').forEach(item=>item.disabled=false);
  }
}

function printable(kind) {
  const titles={certificate:'Certificado de Conquista',carta:'Cartinha do Noel',colorir:'Meu caderno de Natal',historia:'A lanterna de Natal'};
  const dialog=element('dialog');
  const card=element('article','',{className:'certificate'});
  card.append(element('p','Uma Carta do Noel'),element('h2',titles[kind]),element('strong',data.nome));
  if (kind==='certificate') {
    card.append(element('p',data.conquistas?.join(' · ')||'Por todo o carinho que espalhou neste ano.'),element('p','Com carinho, Papai Noel'));
  } else if (kind==='carta') {
    card.append(...scenes(data).map(scene=>element('p',scene[2])),element('p','Com carinho, Papai Noel'));
  } else if (kind==='historia') {
    card.append(element('p','Na véspera de Natal, '+data.nome+' encontrou uma lanterna dourada na janela. A luz apontava para um pequeno trenó parado na neve.'),
      element('p','Ao iluminar a trilha, '+data.nome+' ajudou as renas a encontrar o caminho. Quando o trenó decolou, deixou no céu uma linha de estrelas que parecia escrita à mão.'));
  } else {
    card.append(element('p','Pinte as estrelas e desenhe um presente no centro.'));
    const canvas=element('canvas','',{width:500,height:420});
    const ctx=canvas.getContext('2d');
    ctx.lineWidth=3;
    for (const [x,y] of [[100,95],[400,100],[120,320],[410,305]]) {
      ctx.beginPath();
      for (let i=0;i<10;i++) {
        const a=i*Math.PI/5-Math.PI/2, r=i%2?22:47;
        if(i===0)ctx.moveTo(x+r*Math.cos(a),y+r*Math.sin(a));
        else ctx.lineTo(x+r*Math.cos(a),y+r*Math.sin(a));
      }
      ctx.closePath();ctx.stroke();
    }
    ctx.strokeRect(165,140,170,145);
    card.append(canvas);
  }
  dialog.append(card,buttons(action('Imprimir ou salvar PDF',()=>window.print()),action('Fechar',()=>dialog.close(),'secondary')));
  document.body.append(dialog);
  dialog.onclose=()=>dialog.remove();
  dialog.showModal();
}

function delivery() {
  screen('Recado de '+data.nome+' pronto para montar').focus();
  stage.append(element('p','Pedido simulado. Baixe o vídeo ilustrado sem áudio, ouça a narração no navegador e salve o certificado em PDF.'));
  const canvas=element('canvas','',{id:'preview-canvas',width:360,height:640});
  drawCard(canvas,scenes(data)[0]);
  stage.append(canvas);
  const items=[
    action('Gerar e baixar vídeo',event=>video(data,event.currentTarget)),
    action('Ouvir o recado',()=>listen(scenes(data).map(scene=>scene.slice(1,3).join('. ')).join('. ')),'secondary'),
    action('Abrir certificado',()=>printable('certificate'),'secondary'),
    action('Rever o pedido',checkout,'secondary')
  ];
  for (const [key,label] of offer.extras) {
    if (!data.extras.includes(key)) continue;
    if (key==='segundo'||key==='terceiro') items.push(action('Gerar recado de '+data[key],event=>video({nome:data[key]},event.currentTarget),'secondary'));
    else if (key==='compartilhar') items.push(action('Preparar vídeo para compartilhar',event=>video(data,event.currentTarget,true),'secondary'));
    else items.push(action('Abrir '+label.toLowerCase(),()=>printable(key),'secondary'));
  }
  items.push(action('Criar outro recado',()=>{
    if ('speechSynthesis' in window) speechSynthesis.cancel();
    for (const key of Object.keys(data)) delete data[key];
    go(0);
  },'secondary'));
  stage.append(buttons(...items));
}

get('hero-watch').onclick=()=>{
  const example=get('example');
  example.muted=false;
  example.currentTime=0;
  example.play().catch(()=>{});
  listen('Olá, Nina! Uma carta chegou especialmente para você. Soube que você aprendeu a ler. Que orgulho! Feliz Natal!');
};
go(0,false);

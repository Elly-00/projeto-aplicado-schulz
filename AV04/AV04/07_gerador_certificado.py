"""AV04 - ETL, cálculo volumétrico MMC, SQLite e PDF. Execução: python 07_gerador_certificado.py.
As classes originais da AV03 são reutilizadas sem alteração. Saídas acadêmicas sem assinatura.
"""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from datetime import datetime, date
from decimal import Decimal, ROUND_HALF_UP
import importlib, sqlite3, hashlib, json, math, re, os, sys, unicodedata
from xml.sax.saxutils import escape
import openpyxl
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4

base = importlib.import_module('04_classes')
VERSAO = '1.0 AV04'

def texto(v, campo='', obrigatorio=True):
    if v is None: s = ''
    else:
        s = ''.join(c for c in str(v).replace('\u00a0',' ') if not unicodedata.category(c).startswith('C'))
        s = ' '.join(s.split())
    if re.fullmatch(r'-{2,}|\?{2,}', s) or s.startswith('#') or s == '00/00/0000': s=''
    if obrigatorio and not s: raise ValueError(f'Campo obrigatório ausente: {campo}.')
    return s or None

def numero(v, campo='número'):
    s=texto(v,campo)
    s=re.sub(r'\s*mm$', '', s, flags=re.I)
    if ',' in s: s=s.replace('.','').replace(',','.')
    try: n=Decimal(s)
    except Exception: raise ValueError(f'{campo}: número inválido ({v}).')
    if not n.is_finite(): raise ValueError(f'{campo}: número não finito.')
    return float(n.quantize(Decimal('.0000001'),rounding=ROUND_HALF_UP))

def data(v):
    if isinstance(v,datetime):return v.date().isoformat()
    if isinstance(v,date):return v.isoformat()
    s=texto(v,'data')
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%Y-%m-%d %H:%M:%S'):
        try:return datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    raise ValueError(f'Data inválida: {s}.')

def chave(v):return re.sub(r'[^0-9A-Z]','',texto(v,'código').upper())

def planilha(path, logs):
    """Converte namespaces Strict em memória. Nunca salva nem executa macros da origem."""
    mem=BytesIO(); strict=False
    with ZipFile(path) as src, ZipFile(mem,'w',ZIP_DEFLATED) as dest:
        for inf in src.infolist():
            b=src.read(inf.filename)
            if inf.filename.endswith(('.xml','.rels')):
                for old,new in [(b'http://purl.oclc.org/ooxml/spreadsheetml/main',b'http://schemas.openxmlformats.org/spreadsheetml/2006/main'),(b'http://purl.oclc.org/ooxml/officeDocument/relationships',b'http://schemas.openxmlformats.org/officeDocument/2006/relationships'),(b'http://purl.oclc.org/ooxml/package/relationships',b'http://schemas.openxmlformats.org/package/2006/relationships')]:
                    if old in b:strict=True;b=b.replace(old,new)
            dest.writestr(inf,b)
    if strict: logs.append(dict(regra='RH01',campo=Path(path).name,original='OOXML Strict',resultado='Leitura Transitional em memória'))
    mem.seek(0)
    return openpyxl.load_workbook(mem,data_only=True)

class Ingestor:
    def __init__(self):self.logs=[]
    def t(self,v,c,required=True):
        s=texto(v,c,required)
        if str(v)!=str(s):self.logs.append(dict(regra='RH04-12',campo=c,original=str(v),resultado=s))
        return s
    def n(self,v,c):
        n=numero(v,c)
        if str(v)!=str(n):self.logs.append(dict(regra='RH18-19',campo=c,original=str(v),resultado=n))
        return n
    def ler(self,origem,complemento=None):
        w=planilha(origem,self.logs)
        mestre=planilha(complemento,self.logs) if complemento else w
        if not {'Complemento','Padrões','Incerteza'}.issubset(mestre.sheetnames):
            raise ValueError('Selecione a planilha preenchida como complemento cadastral e de incerteza.')
        c,p,i=mestre['Complemento'],mestre['Padrões'],mestre['Incerteza']
        meta={k:self.t(c[cell].value,k) for k,cell in [('tag','B40'),('descricao','B41'),('fabricante','B43'),('solicitante','B24'),('tecnico','B76'),('matricula','B77'),('procedimento','B6')]}
        meta['revisao']=self.t(c['B4'].value,'revisão')
        meta['padrao']=self.t(p['B3'].value,'padrão');meta['modelo_padrao']=self.t(p['F3'].value,'modelo padrão')
        meta['fabricante_padrao']=self.t(p['G3'].value,'fabricante padrão')
        meta['cert_padrao']=self.t(p['G5'].value,'certificado padrão')
        meta['inicio_padrao']=data(p['F5'].value);meta['validade_padrao']=data(p['I5'].value)
        meta['serie']=self.t(c['B44'].value,'série',False)
        rows=[]
        if 'Report' in w.sheetnames:
            s=w['Report'];tag=re.sub(r'_TESTE$','',self.t(s['B5'].value,'Measurement Plan'),flags=re.I)
            self.logs.append(dict(regra='RH13',campo='Report!B5',original=str(s['B5'].value),resultado=tag))
            if chave(tag)!=chave(meta['tag']):raise ValueError('Instrumento do relatório difere do cadastro complementar.')
            meta['data']=data(s['D5'].value)
            if chave(s['D11'].value)!=chave(meta['padrao']):
                raise ValueError(f"RN13: padrão do relatório {s['D11'].value} difere do cadastro {meta['padrao']}. Confirme e corrija a origem com o laboratório.")
            # Não infere equivalência de nomes abreviados: exige confirmação cadastral na origem.
            if self.t(s['B11'].value,'metrologista').casefold()!=meta['tecnico'].casefold():
                raise ValueError('Técnico do relatório difere do cadastro. Confirme a correspondência na origem.')
            vals=[]
            for row in s.iter_rows(min_row=14,values_only=True):
                if not any(v is not None for v in row[:6]):continue
                name=self.t(row[0],'Characteristic').upper()
                vals.append((name,*[self.n(v,name) for v in row[1:5]],row[5]))
            if not vals or len(vals)%2:raise ValueError('RH26: são necessários dois blocos completos.')
            n=len(vals)//2;a,b=vals[:n],vals[n:]
            if len(set(x[0] for x in a))!=n or set(x[0] for x in a)!=set(x[0] for x in b) or len(set(x[0] for x in b))!=n:
                raise ValueError('RH26: os dois blocos devem conter as mesmas características, sem duplicidade interna.')
            b={x[0]:x for x in b}
            for x in a:
                y=b[x[0]]
                if x[2:5]!=y[2:5]:raise ValueError('Nominal ou tolerâncias divergentes entre as duas leituras.')
                rows.append(dict(parametro=x[0],nominal=x[2],sup=x[3],inf=-abs(x[4]),m1=x[1],m2=y[1]))
                for z in (x,y):
                    if z[5] is not None and abs(self.n(z[5],'Deviation')-(z[1]-z[2]))>1e-7:
                        self.logs.append(dict(regra='RH27',campo=z[0],original=z[5],resultado=round(z[1]-z[2],7)))
        elif 'Registro' in w.sheetnames:
            s=w['Registro'];meta['data']=data(s['C5'].value)
            if numero(s['C12'].value)!=1:raise ValueError('Este MVP aceita apenas a opção 1: MMC volumétrica.')
            if chave(s['C18'].value)!=chave(meta['tag']):raise ValueError('Código da aba Registro difere do cadastro.')
            for nr in range(30,65):
                name=self.t(s[f'B{nr}'].value,f'Registro!B{nr}',False)
                if not name:continue
                v=[self.n(s[f'{col}{nr}'].value,f'Registro!{col}{nr}') for col in 'CDEFG']
                rows.append(dict(parametro=name.upper(),nominal=v[0],sup=v[1],inf=-abs(v[2]),m1=v[3],m2=v[4]))
            self.logs.append(dict(regra='ORIGEM',campo='Registro',original='Planilha preenchida',resultado='Duas leituras F/G; fórmulas derivadas recalculadas em Python'))
        else:raise ValueError('Layout não reconhecido: esperado Report ou Registro.')
        if not rows or len({r['parametro'] for r in rows})!=len(rows):raise ValueError('Medições ausentes ou características duplicadas.')
        if not meta['inicio_padrao']<=meta['data']<meta['validade_padrao']:raise ValueError('RN08: data fora da validade do padrão (limite final exclusivo).')
        for r in rows:
            if r['sup']<0:raise ValueError('Tolerância superior negativa.')
            r['media']=round((r['m1']+r['m2'])/2,7)
            r['s']=abs(r['m1']-r['m2'])/math.sqrt(2)
        # Componentes estáticos vêm das células de entrada; não se confia em G56/G58 armazenadas.
        params={k:self.n(ws[cell].value,cell) for k,ws,cell in [('u_mmc',p,'C5'),('erro_mmc',p,'B5'),('u_esfera',i,'B50'),('repetitividade',i,'B51'),('resolucao',i,'B52'),('delta_temp',i,'C45'),('variacao_temp',i,'H45')]}
        if any(params[k]<0 for k in params if k!='erro_mmc'):raise ValueError('Componente de incerteza negativo.')
        if params['resolucao']==0 or params['u_mmc']==0:raise ValueError('RH08: resolução e incerteza do padrão devem ser preenchidas e positivas.')
        budget=calcular_incerteza(rows,params)
        meta.update(budget);meta['parametros_incerteza']=params
        for r in rows:
            m=base.Medicao(1,1,r['parametro'],r['nominal'],r['sup'],r['inf'],r['media'],budget['U_usada'],meta['data'])
            r['erro']=m.calcular_erro();r['status']=m.validar_status()
        meta['status']='REPROVADO' if any(r['status']=='REPROVADO' for r in rows) else 'APROVADO'
        meta['origens']=[{'nome':Path(f).name,'sha256':hashlib.sha256(Path(f).read_bytes()).hexdigest()} for f in dict.fromkeys([str(origem)]+([str(complemento)] if complemento else []))]
        return meta,rows,self.logs

def calcular_incerteza(rows,p):
    """Reproduz Incerteza!48:63 e Registro!D66, orçamento volumétrico do modelo recebido."""
    L=max(abs(r['nominal']) for r in rows)
    g=[max(r['s'] for r in rows)*1000/math.sqrt(2),p['u_mmc']/2,p['u_esfera']/2,p['repetitividade']/math.sqrt(3),p['resolucao']/(2*math.sqrt(3)),p['erro_mmc']/math.sqrt(3),p['variacao_temp']*.000002/(math.sqrt(3)*math.sqrt(6))*L*1000,p['delta_temp']/math.sqrt(3)*L*11.5*.001]
    uc=math.sqrt(sum(x*x for x in g));den=sum(x**4/v for x,v in zip(g,[1]+[1000]*7))
    veff=math.floor(uc**4/den) if den else 1000000000
    faixas=[(2,13.97),(3,4.53),(4,3.31),(5,2.87),(6,2.65),(7,2.52),(8,2.43),(10,2.37),(12,2.28),(14,2.23),(16,2.2),(18,2.17),(20,2.15),(25,2.13),(30,2.11),(35,2.09),(40,2.07),(50,2.06),(60,2.05),(80,2.04),(100,2.03),(101,2.02)]
    k=next((k for limite,k in faixas if veff<limite),2)
    U=uc*k/1000
    # Compatibilidade explícita com Registro!D66 e AV03. O bruto também é armazenado.
    used=float(Decimal(str(U)).quantize(Decimal('.001'),rounding=ROUND_HALF_UP))
    return dict(uc_um=uc,veff=veff,k=k,U_bruta=U,U_usada=used,componentes_um=g)

class BancoFinal(base.BancoDados):
    def criar_tabelas(self):
        super().criar_tabelas()
        self._conn.executescript('''
        CREATE TABLE IF NOT EXISTS calibracoes(id INTEGER PRIMARY KEY, ano INTEGER NOT NULL, numero INTEGER NOT NULL, metadata TEXT NOT NULL, pdf BLOB, UNIQUE(ano,numero));
        CREATE TABLE IF NOT EXISTS resultados(calibracao_id INTEGER REFERENCES calibracoes(id),medicao_id INTEGER UNIQUE REFERENCES medicoes(id_medicao),leituras TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS fontes(calibracao_id INTEGER REFERENCES calibracoes(id),nome TEXT,hash TEXT,conteudo BLOB);
        CREATE TABLE IF NOT EXISTS logs(calibracao_id INTEGER REFERENCES calibracoes(id),dados TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS excecoes(id INTEGER PRIMARY KEY,instante TEXT DEFAULT CURRENT_TIMESTAMP,arquivo TEXT,motivo TEXT);
        CREATE TRIGGER IF NOT EXISTS impedir_update_medicao BEFORE UPDATE ON medicoes WHEN EXISTS(SELECT 1 FROM resultados r JOIN calibracoes c ON c.id=r.calibracao_id WHERE r.medicao_id=OLD.id_medicao AND c.pdf IS NOT NULL) BEGIN SELECT RAISE(ABORT,'Medição emitida é imutável'); END;
        CREATE TRIGGER IF NOT EXISTS impedir_delete_medicao BEFORE DELETE ON medicoes WHEN EXISTS(SELECT 1 FROM resultados WHERE medicao_id=OLD.id_medicao) BEGIN SELECT RAISE(ABORT,'Medição vinculada é imutável'); END;
        CREATE TRIGGER IF NOT EXISTS impedir_update_cert BEFORE UPDATE ON calibracoes WHEN OLD.pdf IS NOT NULL BEGIN SELECT RAISE(ABORT,'Certificado emitido é imutável'); END;
        CREATE TRIGGER IF NOT EXISTS impedir_delete_cert BEFORE DELETE ON calibracoes BEGIN SELECT RAISE(ABORT,'Certificado emitido é imutável'); END;
        ''')
    def consulta(self,id):
        return self._conn.execute('''SELECT m.*,e.codigo_tag,e.descricao,e.fabricante,t.nome AS tecnico,t.matricula FROM resultados r JOIN medicoes m ON m.id_medicao=r.medicao_id JOIN equipamentos e ON e.id_equipamento=m.id_equipamento JOIN tecnicos t ON t.id_tecnico=m.id_tecnico WHERE r.calibracao_id=? ORDER BY m.id_medicao''',(id,)).fetchall()
    def emitir(self,meta,rows,logs,origens):
        conn=self._conn
        conn.execute('BEGIN IMMEDIATE')
        try:
            ano=int(meta['data'][:4]);num=conn.execute('SELECT COALESCE(MAX(numero),0)+1 FROM calibracoes WHERE ano=?',(ano,)).fetchone()[0]
            meta=dict(meta,numero=f'{num:05d}/{ano}',versao_app=VERSAO)
            t=base.Tecnico(meta['matricula'],meta['tecnico'],meta['solicitante']);e=base.Equipamento(meta['tag'],meta['descricao'],meta['fabricante'])
            # Recusa reutilização de cadastro com identificação conflitante; não reescreve o histórico.
            old=conn.execute('SELECT * FROM tecnicos WHERE matricula=?',(t.matricula,)).fetchone()
            if old and (old['nome']!=t.nome or old['setor']!=t.setor):raise ValueError('Matrícula já cadastrada com nome/setor diferente.')
            conn.execute('INSERT OR IGNORE INTO tecnicos(matricula,nome,setor) VALUES(?,?,?)',(t.matricula,t.nome,t.setor))
            tid=conn.execute('SELECT id_tecnico FROM tecnicos WHERE matricula=?',(t.matricula,)).fetchone()[0]
            old=conn.execute('SELECT * FROM equipamentos WHERE codigo_tag=?',(e.codigo_tag,)).fetchone()
            if old and (old['descricao']!=e.descricao or old['fabricante']!=e.fabricante):raise ValueError('TAG já cadastrada com descrição/fabricante diferente.')
            conn.execute('INSERT OR IGNORE INTO equipamentos(codigo_tag,descricao,fabricante) VALUES(?,?,?)',(e.codigo_tag,e.descricao,e.fabricante))
            eid=conn.execute('SELECT id_equipamento FROM equipamentos WHERE codigo_tag=?',(e.codigo_tag,)).fetchone()[0]
            cid=conn.execute('INSERT INTO calibracoes(ano,numero,metadata) VALUES(?,?,?)',(ano,num,json.dumps(meta,ensure_ascii=False))).lastrowid
            for r in rows:
                m=base.Medicao(eid,tid,r['parametro'],r['nominal'],r['sup'],r['inf'],r['media'],meta['U_usada'],meta['data'])
                mid=conn.execute('INSERT INTO medicoes(id_equipamento,id_tecnico,parametro,valor_nominal,tol_superior,tol_inferior,valor_obtido,incerteza_expandida,erro,status,data_calibracao) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(eid,tid,m.parametro,m.valor_nominal,m.tol_superior,m.tol_inferior,m.valor_obtido,m.incerteza_expandida,m.calcular_erro(),m.validar_status(),m.data_calibracao)).lastrowid
                conn.execute('INSERT INTO resultados VALUES(?,?,?)',(cid,mid,json.dumps(r)))
            conn.execute('INSERT INTO logs VALUES(?,?)',(cid,json.dumps(logs,ensure_ascii=False)))
            for f in dict.fromkeys(str(x) for x in origens):
                b=Path(f).read_bytes();h=hashlib.sha256(b).hexdigest()
                if not any(x['sha256']==h for x in meta['origens']):raise ValueError('Arquivo alterado durante o processamento. Reimporte.')
                conn.execute('INSERT INTO fontes VALUES(?,?,?,?)',(cid,Path(f).name,h,b))
            # PDF gerado exclusivamente com resultados consultados por JOIN.
            pdf=gerar_pdf(meta,self.consulta(cid))
            conn.execute('UPDATE calibracoes SET pdf=? WHERE id=?',(pdf,cid));conn.commit()
            return cid,meta,pdf
        except Exception:conn.rollback();raise
    def registrar_erro(self,arquivo,motivo):
        with self._conn:self._conn.execute('INSERT INTO excecoes(arquivo,motivo) VALUES(?,?)',(str(arquivo),str(motivo)))

def gerar_pdf(meta,rows):
    mem=BytesIO();styles=getSampleStyleSheet();body=styles['BodyText'];body.fontSize=8.5;body.leading=11
    styles['Heading2'].fontSize=12;styles['Heading2'].leading=15;styles['Heading2'].spaceBefore=8;styles['Heading2'].spaceAfter=5
    P=lambda s:Paragraph(escape(str(s)),body)
    story=[Paragraph('Certificado de calibração',styles['Title']),P('MVP ACADÊMICO - SEM VALIDADE PARA LIBERAÇÃO INDUSTRIAL'),P(f"Nº {meta['numero']} | Data da calibração: {datetime.fromisoformat(meta['data']).strftime('%d/%m/%Y')} | Resultado: {meta['status']}"),Spacer(1,12)]
    for title,txt in [('1 Descrição do instrumento',f"{meta['tag']} - {meta['descricao']} | Fabricante: {meta['fabricante']} | Solicitante: {meta['solicitante']}"),('2 Padrão utilizado',f"MMC {meta['padrao']} - {meta['modelo_padrao']} - {meta['fabricante_padrao']}. Certificado {meta['cert_padrao']}. Validade: {meta['validade_padrao']}."),('3 Procedimento',f"{meta['procedimento']} revisão {meta['revisao']}. Resultados em milímetro, referenciados a 20 °C. Média de duas leituras.")]:
        story.extend([Paragraph(title,styles['Heading2']),P(txt)])
    story.append(Paragraph('4 Resultados em mm',styles['Heading2']))
    header=['Parâmetro','Nominal','Tol. +','Tol. -','Obtido','Erro','Situação']
    table=[[P(x) for x in header]]
    for r in rows:
        table.append([P(r['parametro'])]+[P(f'{r[k]:.3f}'.replace('.',',')) for k in ['valor_nominal','tol_superior','tol_inferior','valor_obtido','erro']]+[P(r['status'])])
    tb=Table(table,colWidths=[133,49,43,43,49,45,89],repeatRows=1)
    tb.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e1eaf0')),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),4),('LINEBELOW',(0,0),(-1,-1),.25,colors.lightgrey)]))
    story.append(tb)
    story.extend([Paragraph('5 Incerteza e regra de decisão',styles['Heading2']),P(f"U apresentada e usada na decisão: {meta['U_usada']:.3f} mm; U antes do arredondamento: {meta['U_bruta']:.7f} mm; k = {meta['k']}; graus de liberdade efetivos = {meta['veff']}."),P('Regra: obtido - U ≥ nominal + tolerância inferior e obtido + U ≤ nominal + tolerância superior. Reproduz o arredondamento de Registro!D66; a política de decisão deve ser homologada pelo laboratório.'),Paragraph('6 Responsabilidade e rastreabilidade',styles['Heading2']),P(f"Técnico informado: {meta['tecnico']} | Matrícula: {meta['matricula']}. Documento acadêmico sem assinatura de signatário autorizado."),P('A numeração pertence à base acadêmica deste aplicativo. Não substitui o certificado original da Schulz.')])
    for f in meta['origens']:story.append(P(f"Origem: {f['nome']} | SHA-256: {f['sha256']}"))
    def rodape(c,d):
        c.setFont('Helvetica',8);c.drawString(40,24,'Projeto Aplicado I | Schulz | MVP acadêmico');c.drawRightString(A4[0]-40,24,f'Página {d.page}')
    SimpleDocTemplate(mem,pagesize=A4,rightMargin=35,leftMargin=35,topMargin=32,bottomMargin=40).build(story,onFirstPage=rodape,onLaterPages=rodape)
    return mem.getvalue()

def processar(origem,complemento,pasta):
    pasta=Path(pasta);pasta.mkdir(parents=True,exist_ok=True)
    with BancoFinal(str(pasta/'calibracao_schulz.db')) as db:
        db.criar_tabelas()
        try:
            meta,rows,logs=Ingestor().ler(origem,complemento)
            cid,meta,pdf=db.emitir(meta,rows,logs,[origem]+([complemento] if complemento else []))
        except Exception as exc:db.registrar_erro(origem,exc);raise
    out=pasta/('Certificado_'+meta['numero'].replace('/','_')+'.pdf')
    out.write_bytes(pdf)
    return out,meta,rows

def abrir(p):
    if sys.platform=='win32':os.startfile(str(p))
    else:
        import subprocess
        subprocess.Popen(['xdg-open',str(p)])

class Interface:
    def __init__(self,root):
        import tkinter as tk
        from tkinter import ttk
        self.root=root;self.origem=None;self.comp=None
        self.pasta=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'SchulzCalibracao'
        root.title('Schulz | Calibração - MVP acadêmico');root.geometry('1080x690')
        main=ttk.Frame(root,padding=20);main.pack(fill='both',expand=True)
        ttk.Label(main,text='Calibração de dispositivos',font=('Arial',20,'bold')).pack(anchor='w')
        ttk.Label(main,text='Projeto Aplicado I | MMC volumétrica | Demonstração acadêmica sem assinatura').pack(anchor='w',pady=(5,15))
        bar=ttk.Frame(main);bar.pack(fill='x')
        for title,cmd in [('1 Selecionar planilha',self.selecionar),('Complemento para Report',self.complemento),('2 Importar e gerar PDF',self.gerar),('Consultar histórico',self.historico),('Abrir pasta de saída',lambda:abrir(self.pasta))]:
            ttk.Button(bar,text=title,command=cmd).pack(side='left',padx=3)
        self.msg=tk.StringVar(value='Selecione a planilha preenchida ou o relatório Report com complemento cadastral.')
        ttk.Label(main,textvariable=self.msg,wraplength=1000).pack(fill='x',pady=15)
        self.res=tk.StringVar(value='Aguardando importação')
        ttk.Label(main,textvariable=self.res,font=('Arial',16,'bold')).pack(anchor='w',pady=8)
        cols=('parametro','nominal','sup','inf','media','erro','status')
        self.tab=ttk.Treeview(main,columns=cols,show='headings',height=16)
        for c,label in zip(cols,['Parâmetro','Nominal','Tol. +','Tol. -','Obtido','Erro','Situação']):
            self.tab.heading(c,text=label);self.tab.column(c,width=230 if c=='parametro' else 112)
        self.tab.tag_configure('REPROVADO',foreground='#a42222');self.tab.tag_configure('APROVADO',foreground='#206344')
        self.tab.pack(fill='both',expand=True)
        ttk.Label(main,text=f'Dados e PDFs: {self.pasta}',wraplength=1000).pack(anchor='w',pady=10)
    def selecionar(self):
        from tkinter import filedialog
        f=filedialog.askopenfilename(filetypes=[('Planilhas Excel','*.xlsx *.xlsm')])
        if f:self.origem=f;self.comp=None;self.msg.set('Origem: '+f)
    def complemento(self):
        from tkinter import filedialog
        f=filedialog.askopenfilename(title='Planilha preenchida com Complemento, Padrões e Incerteza',filetypes=[('Planilhas Excel','*.xlsx *.xlsm')])
        if f:self.comp=f;self.msg.set(f'Origem: {self.origem}\nComplemento: {f}')
    def gerar(self):
        from tkinter import messagebox
        if not self.origem:messagebox.showerror('Arquivo necessário','Selecione uma planilha.');return
        try:
            out,meta,rows=processar(self.origem,self.comp,self.pasta)
            self.mostrar(meta,rows);self.msg.set(f'PDF salvo: {out}')
        except Exception as e:self.res.set('IMPORTAÇÃO BLOQUEADA');self.msg.set(str(e));messagebox.showerror('Não foi possível emitir',str(e))
    def mostrar(self,meta,rows):
        self.tab.delete(*self.tab.get_children())
        for r in rows:self.tab.insert('', 'end', values=[r['parametro']]+[f"{r[k]:.3f}" for k in ['nominal','sup','inf','media','erro']]+[r['status']],tags=(r['status'],))
        a=sum(r['status']=='APROVADO' for r in rows)
        self.res.set(f"{meta['status']} | {a} aprovadas | {len(rows)-a} reprovadas | U {meta['U_usada']:.3f} mm | k {meta['k']}")
    def historico(self):
        import tkinter as tk
        from tkinter import ttk,messagebox
        self.pasta.mkdir(parents=True,exist_ok=True)
        top=tk.Toplevel(self.root);top.title('Histórico e exceções');top.geometry('850x450')
        box=tk.Listbox(top,width=120);box.pack(fill='both',expand=True,padx=10,pady=10)
        with BancoFinal(str(self.pasta/'calibracao_schulz.db')) as db:
            db.criar_tabelas();records=db._conn.execute('SELECT id,metadata,pdf FROM calibracoes ORDER BY id DESC').fetchall()
            for r in records:
                m=json.loads(r['metadata']);box.insert('end',f"{m['numero']} | {m['data']} | {m['tag']} | {m['status']}")
            erros=db._conn.execute('SELECT instante,motivo FROM excecoes ORDER BY id DESC LIMIT 10').fetchall()
        def exportar():
            if not box.curselection():return
            r=records[box.curselection()[0]];m=json.loads(r['metadata']);p=self.pasta/('Certificado_'+m['numero'].replace('/','_')+'.pdf');p.write_bytes(r['pdf']);abrir(p)
        ttk.Button(top,text='Abrir PDF selecionado',command=exportar).pack()
        for e in erros:ttk.Label(top,text=f'{e[0]}: {e[1]}',wraplength=800).pack(anchor='w')

if __name__=='__main__':
    import tkinter as tk
    root=tk.Tk();Interface(root);root.mainloop()

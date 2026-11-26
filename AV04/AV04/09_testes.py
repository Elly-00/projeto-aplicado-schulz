"""Testes de integração. Usa base temporária, sem alterar a base do usuário."""
import importlib, unittest, tempfile, json, sqlite3
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook
m=importlib.import_module('07_gerador_certificado')
ROOT=Path(__file__).resolve().parent
REAL=next((ROOT/'entradas').glob('Planilha do Software*'))
RAW=next((ROOT/'entradas').glob('Registro MMC*'))

def exemplo(path,valor=10.0,padrao='500011',nome='DIÂMETRO TESTE'):
    w=Workbook();s=w.active;s.title='Report'
    s['B5']='703.1208_TESTE';s['D5']='2026-08-26';s['B11']='Jose Alcides Rosa Junior';s['D11']=padrao
    for nr,val in [(14,valor),(15,valor)]:
        for col,v in enumerate([nome,val,10.0,.1,-.1,0],1):s.cell(nr,col,v)
    w.save(path)

class Testes(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
        self.xls=self.p/'teste.xlsx';exemplo(self.xls)
    def tearDown(self):self.tmp.cleanup()
    def test_01_modelo_real_incerteza_e_resultados(self):
        out,meta,rows=m.processar(REAL,None,self.p)
        self.assertAlmostEqual(meta['U_bruta'],.002076897738299702,places=12)
        self.assertEqual((meta['veff'],meta['k'],meta['U_usada']),(12,2.23,.002))
        self.assertEqual(sum(r['status']=='APROVADO' for r in rows),8)
        self.assertEqual(len(rows),14);self.assertEqual(meta['status'],'REPROVADO')
        self.assertTrue(out.read_bytes().startswith(b'%PDF'))
    def test_02_aprovado_sintetico(self):
        _,meta,rows=m.processar(self.xls,REAL,self.p)
        self.assertEqual(meta['status'],'APROVADO')
    def test_03_reprovado_sintetico(self):
        exemplo(self.xls,10.3)
        _,meta,_=m.processar(self.xls,REAL,self.p);self.assertEqual(meta['status'],'REPROVADO')
    def test_04_padrao_divergente_original(self):
        with self.assertRaisesRegex(ValueError,'RN13'):m.processar(RAW,REAL,self.p)
        with sqlite3.connect(self.p/'calibracao_schulz.db') as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM medicoes').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM excecoes').fetchone()[0],1)
    def editar(self,cell,v):
        w=m.openpyxl.load_workbook(self.xls);w.active[cell]=v;w.save(self.xls)
    def test_05_data_limite_bloqueada(self):
        self.editar('D5','2026-08-31')
        with self.assertRaisesRegex(ValueError,'RN08'):m.processar(self.xls,REAL,self.p)
    def test_06_leitura_ausente(self):
        self.editar('B15',None)
        with self.assertRaisesRegex(ValueError,'obrigatório'):m.processar(self.xls,REAL,self.p)
    def test_07_blocos_diferentes(self):
        self.editar('A15','OUTRO')
        with self.assertRaisesRegex(ValueError,'RH26'):m.processar(self.xls,REAL,self.p)
    def test_08_numero_nao_finito(self):
        for v in ['nan','inf','-inf','abc']:
            with self.assertRaises(ValueError):m.numero(v)
    def test_09_saneamento(self):
        self.assertEqual(m.numero('1.234,567 mm'),1234.567)
        self.assertEqual(m.texto('  a\u00a0 b\x00 '),'a b')
        self.assertIsNone(m.texto('-----',obrigatorio=False))
        self.assertEqual(m.numero('0'),0)
    def test_10_rollback_pdf(self):
        with patch.object(m,'gerar_pdf',side_effect=RuntimeError('Falha simulada')):
            with self.assertRaises(RuntimeError):m.processar(self.xls,REAL,self.p)
        with sqlite3.connect(self.p/'calibracao_schulz.db') as c:
            for table in ['tecnicos','equipamentos','medicoes','calibracoes']:
                self.assertEqual(c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],0)
        _,meta,_=m.processar(self.xls,REAL,self.p);self.assertEqual(meta['numero'],'00001/2026')
    def test_11_historico_separado_e_imutavel(self):
        m.processar(self.xls,REAL,self.p);m.processar(REAL,None,self.p)
        with m.BancoFinal(str(self.p/'calibracao_schulz.db')) as db:
            self.assertEqual(len(db.consulta(1)),1);self.assertEqual(len(db.consulta(2)),14)
            with self.assertRaises(sqlite3.IntegrityError):db._conn.execute('UPDATE medicoes SET valor_obtido=0 WHERE id_medicao=1')
    def test_12_limites_inclusivos(self):
        for v in (9.902,10.098):
            obj=m.base.Medicao(1,1,'TESTE',10,.1,-.1,v,.002,'2026-08-26');self.assertEqual(obj.validar_status(),'APROVADO')
        obj=m.base.Medicao(1,1,'TESTE',10,.1,-.1,10.0980001,.002,'2026-08-26');self.assertEqual(obj.validar_status(),'REPROVADO')
    def test_13_fk_ativa(self):
        with m.BancoFinal(str(self.p/'teste.db')) as db:
            db.criar_tabelas();self.assertEqual(db._conn.execute('PRAGMA foreign_keys').fetchone()[0],1)
    def test_14_tolerancia_inferior_positiva(self):
        self.editar('E14',.1);self.editar('E15',.1)
        _,rows,_=m.Ingestor().ler(self.xls,REAL);self.assertEqual(rows[0]['inf'],-.1)
    def test_15_origem_arquivada(self):
        m.processar(REAL,None,self.p)
        with sqlite3.connect(self.p/'calibracao_schulz.db') as c:
            b=c.execute('SELECT conteudo FROM fontes').fetchone()[0]
            self.assertEqual(b,REAL.read_bytes())
    def test_16_multiplas_paginas(self):
        meta,rows,_=m.Ingestor().ler(REAL);meta['numero']='TESTE/2026'
        with m.BancoFinal(str(self.p/'teste.db')) as db:
            db.criar_tabelas();cid,_,pdf=db.emitir(meta,rows,[],[REAL]);r=db.consulta(cid)
            self.assertTrue(m.gerar_pdf(meta,r*5).startswith(b'%PDF'))

if __name__=='__main__':unittest.main(verbosity=2)

import requests
import json
import logging
from datetime import datetime
from typing import Dict, Tuple
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import anthropic
import os
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class WebMonitorGithubActions:
    def __init__(self):
        self.config = self._load_config()
        self.anthropic_api_key = os.environ.get('ANTHROPIC_API_KEY')
        self.email_config = {
            'smtp_server': os.environ.get('SMTP_SERVER', 'smtp.gmail.com'),
            'smtp_port': int(os.environ.get('SMTP_PORT', 587)),
            'from_email': os.environ.get('FROM_EMAIL'),
            'password': os.environ.get('EMAIL_PASSWORD'),
            'to_emails': os.environ.get('TO_EMAILS', '').split(',')
        }
    
    def _load_config(self) -> Dict:
        config_file = os.environ.get('CONFIG_FILE', 'monitor_config.json')
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                logger.info(f"Configuración cargada desde {config_file}")
                return config
        except FileNotFoundError:
            logger.error(f"Archivo {config_file} no encontrado")
            sys.exit(1)
    
    def capture_page(self, url: str, timeout: int = 30) -> Tuple[bool, int, str]:
        try:
            logger.info(f"Capturando {url}...")
            response = requests.get(url, timeout=timeout, allow_redirects=True, headers={'User-Agent': 'Mozilla/5.0'})
            status_code = response.status_code
            html_content = response.text[:50000]
            logger.info(f"✓ Captura exitosa: {url} - Status {status_code}")
            return True, status_code, html_content
        except Exception as e:
            logger.error(f"❌ Error capturando {url}: {str(e)}")
            return False, 500, ''
    
    def analyze_with_claude(self, page_config: Dict, html_content: str, status_code: int) -> Dict:
        if not self.anthropic_api_key:
            logger.warning("ANTHROPIC_API_KEY no configurada, usando análisis básico")
            return self._basic_analysis(page_config, html_content, status_code)
        
        logger.info(f"Analizando {page_config['name']} con Claude...")
        expected_keywords = page_config.get('expected_keywords', [])
        expected_codes = page_config.get('check_status_codes', [200])
        
        prompt = f"""Eres un experto en QA. Analiza si esta página web funciona correctamente.

PÁGINA: {page_config['name']}
URL: {page_config['url']}
STATUS HTTP: {status_code}
ESPERADO: {', '.join(map(str, expected_codes))}
PALABRAS CLAVE: {', '.join(expected_keywords) if expected_keywords else 'Ninguna'}

CONTENIDO HTML (primeros 10KB):
{html_content[:10000]}

ANÁLISIS:
1. ¿El código {status_code} indica error?
2. ¿Faltan palabras clave?
3. ¿Hay indicadores de error?

RESPONDE SOLO EN JSON:
{{"is_healthy": true/false, "issues": ["lista"], "summary": "resumen"}}"""
        
        try:
            client = anthropic.Anthropic(api_key=self.anthropic_api_key)
            response = client.messages.create(model="claude-3-5-sonnet-20241022", max_tokens=300, messages=[{"role": "user", "content": prompt}])
            response_text = response.content[0].text
            if '`json' in response_text:
                response_text = response_text.split('`json')[1].split('`')[0]
            elif '`' in response_text:
                response_text = response_text.split('`')[1].split('`')[0]
            analysis = json.loads(response_text.strip())
            return {'timestamp': datetime.utcnow().isoformat(), 'page_name': page_config['name'], 'url': page_config['url'], 'status_code': status_code, 'is_healthy': analysis.get('is_healthy', True), 'issues': analysis.get('issues', []), 'summary': analysis.get('summary', ''), 'analyzed_by': 'claude'}
        except Exception as e:
            logger.error(f"Error con Claude API: {e}")
            return self._basic_analysis(page_config, html_content, status_code)
    
    def _basic_analysis(self, page_config: Dict, html_content: str, status_code: int) -> Dict:
        logger.warning(f"Usando análisis básico para {page_config['name']}")
        is_healthy = True
        issues = []
        expected_codes = page_config.get('check_status_codes', [200])
        if status_code not in expected_codes:
            is_healthy = False
            issues.append(f"Error HTTP {status_code}")
        if not html_content or len(html_content) < 500:
            is_healthy = False
            issues.append(f"Contenido muy pequeño")
        for keyword in page_config.get('expected_keywords', []):
            if keyword.lower() not in html_content.lower():
                is_healthy = False
                issues.append(f"Elemento faltante: {keyword}")
        return {'timestamp': datetime.utcnow().isoformat(), 'page_name': page_config['name'], 'url': page_config['url'], 'status_code': status_code, 'is_healthy': is_healthy, 'issues': issues, 'summary': 'Análisis básico', 'analyzed_by': 'basic'}
    
    def send_email_alert(self, analysis: Dict):
        if not self.config.get('alerts', {}).get('enabled', False):
            return
        if self.config['alerts'].get('type') != 'email':
            return
        if not self.email_config['from_email'] or not self.email_config['to_emails']:
            logger.warning("Configuración de email incompleta")
            return
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"🚨 ALERTA: {analysis['page_name']} no funciona"
            msg['From'] = self.email_config['from_email']
            msg['To'] = ', '.join(self.email_config['to_emails'])
            body = f"ALERTA\n\nPágina: {analysis['page_name']}\nURL: {analysis['url']}\nEstado: {'ERROR' if not analysis['is_healthy'] else 'OK'}\nProblemas: {', '.join(analysis['issues'])}"
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            with smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port']) as server:
                server.starttls()
                server.login(self.email_config['from_email'], self.email_config['password'])
                server.send_message(msg)
            logger.info("✓ Email enviado")
        except Exception as e:
            logger.error(f"❌ Error enviando email: {e}")
    
    def check_page(self, page_config: Dict) -> Dict:
        logger.info(f"=== Verificando: {page_config['name']} ===")
        success, status_code, html_content = self.capture_page(page_config['url'], page_config.get('timeout', 30))
        if not success:
            analysis = {'timestamp': datetime.utcnow().isoformat(), 'page_name': page_config['name'], 'url': page_config['url'], 'status_code': status_code, 'is_healthy': False, 'issues': [f"Error capturando página: HTTP {status_code}"], 'summary': 'No se pudo acceder'}
        else:
            analysis = self.analyze_with_claude(page_config, html_content, status_code)
        if not analysis['is_healthy']:
            self.send_email_alert(analysis)
        else:
            logger.info(f"✓ {page_config['name']} está operativo")
        return analysis
    
    def run(self) -> int:
        logger.info(f"=== Iniciando monitoreo ===\n")
        results = []
        for page_config in self.config.get('pages', []):
            try:
                result = self.check_page(page_config)
                results.append(result)
            except Exception as e:
                logger.error(f"❌ Error verificando {page_config.get('name', 'Unknown')}: {e}")
        logger.info(f"\n=== Resumen ===")
        logger.info(f"Total páginas: {len(results)}")
        logger.info(f"Operativas: {sum(1 for r in results if r['is_healthy'])} ✓")
        logger.info(f"Con errores: {sum(1 for r in results if not r['is_healthy'])} ✗")
        return 0 if all(r['is_healthy'] for r in results) else 1

def main():
    try:
        monitor = WebMonitorGithubActions()
        exit_code = monitor.run()
        sys.exit(exit_code)
    except Exception as e:
        logger.error(f"Error fatal: {e}", exc_info=True)
        sys.exit(1)

if __name__ == '__main__':
    main()

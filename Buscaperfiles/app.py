import streamlit as st
import time
import random
import csv
import re
import os
from datetime import datetime
from urllib.parse import quote_plus, urlparse
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import base64

# Configuración de la página
st.set_page_config(
    page_title="LinkedIn Profile Scraper",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado para mejorar la apariencia
st.markdown("""
<style>
/* Estilos para la tabla de resultados */
.dataframe {
    border-collapse: collapse;
    width: 100%;
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    border-radius: 10px;
    overflow: hidden;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

.dataframe th {
    background-color: #0A66C2; /* Color LinkedIn */
    color: white;
    font-weight: bold;
    text-align: left;
    padding: 12px 15px;
}

.dataframe td {
    padding: 12px 15px;
    border-bottom: 1px solid #f1f1f1;
}

.dataframe tr:nth-child(even) {
    background-color: #f9f9f9;
}

.dataframe tr:hover {
    background-color: #f1f8ff;
}

/* Estilos para los botones de LinkedIn */
.linkedin-btn {
    display: inline-block;
    background-color: #0A66C2;
    color: white;
    padding: 8px 12px;
    border-radius: 6px;
    text-align: center;
    text-decoration: none;
    font-weight: 500;
    transition: all 0.3s ease;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.linkedin-btn:hover {
    background-color: #004182;
    transform: translateY(-2px);
    box-shadow: 0 4px 8px rgba(0, 0, 0, 0.2);
}

/* Estilos para las tarjetas de perfil */
.profile-card {
    background-color: white;
    border-radius: 10px;
    padding: 20px;
    margin-bottom: 15px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    transition: transform 0.3s ease;
}

.profile-card:hover {
    transform: translateY(-5px);
}

.profile-name {
    font-size: 18px;
    font-weight: bold;
    color: #333;
    margin-bottom: 5px;
}

.profile-position {
    font-size: 14px;
    color: #666;
    margin-bottom: 5px;
}

.profile-company {
    font-size: 14px;
    color: #0A66C2;
    font-weight: 500;
    margin-bottom: 10px;
}

/* Estilos para el contenedor principal */
.main-header {
    background: linear-gradient(to right, #0A66C2, #004182);
    color: white;
    padding: 20px;
    border-radius: 10px;
    margin-bottom: 20px;
    text-align: center;
}

.result-count {
    background-color: #e7f3ff;
    color: #0A66C2;
    padding: 10px 15px;
    border-radius: 20px;
    font-weight: bold;
    display: inline-block;
    margin-bottom: 20px;
}

/* Estilos para el modo de visualización */
.view-toggle {
    display: flex;
    justify-content: flex-end;
    margin-bottom: 15px;
}

.view-toggle button {
    background-color: #f1f1f1;
    border: none;
    padding: 8px 12px;
    margin-left: 5px;
    border-radius: 5px;
    cursor: pointer;
}

.view-toggle button.active {
    background-color: #0A66C2;
    color: white;
}
</style>
""", unsafe_allow_html=True)

# Funciones del scraper (basadas en el código original que funcionaba)
def setup_driver(headless=False):
    """Configura y devuelve una instancia del navegador Chrome con Selenium"""
    chrome_options = Options()
    
    # Opciones para hacer que el navegador parezca más "humano"
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)
    
    # Mantener estas opciones
    if headless:
        chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    
    # User-agent más actualizado
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/120.0.0.0 Safari/537.36")
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    
    # Ejecutar script para ocultar propiedades de webdriver
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    return driver

def search_google(driver, query, num_pages=5, debug=True, manual_captcha=False):
    """Busca en Google y devuelve HTML de varias páginas de resultados"""
    all_html = ""
    
    # Codificar la consulta para URL
    encoded_query = quote_plus(query)
    
    # Crear directorio de depuración si no existe
    if debug and not os.path.exists("debug"):
        os.makedirs("debug")
    
    for page in range(num_pages):
        start = page * 10
        url = f"https://www.google.com/search?q={encoded_query}&start={start}"
        
        try:
            driver.get(url)
            
            # Esperar más tiempo para que la página cargue completamente
            time.sleep(random.uniform(3, 6))
            
            # Verificar si hay CAPTCHA
            page_source = driver.page_source.lower()
            if "captcha" in page_source or "unusual traffic" in page_source or "robot" in page_source:
                if manual_captcha and not driver.execute_script("return document.hidden"):
                    st.warning("🚫 Google ha detectado tráfico inusual o ha mostrado un CAPTCHA.")
                    st.info("Por favor, resuelve el CAPTCHA manualmente en la ventana del navegador.")
                    st.info("Esperando a que se resuelva el CAPTCHA...")
                    
                    # Esperar hasta que el CAPTCHA se resuelva (máximo 5 minutos)
                    max_wait_time = 300  # 5 minutos
                    start_time = time.time()
                    
                    while time.time() - start_time < max_wait_time:
                        time.sleep(5)
                        # Verificar si el CAPTCHA se ha resuelto
                        if "captcha" not in driver.page_source.lower() and "unusual traffic" not in driver.page_source.lower():
                            st.success("✅ CAPTCHA resuelto. Continuando con la búsqueda...")
                            break
                    
                    # Si después de esperar el CAPTCHA sigue ahí, salimos
                    if "captcha" in driver.page_source.lower() or "unusual traffic" in driver.page_source.lower():
                        st.error("❌ Tiempo de espera agotado. No se pudo resolver el CAPTCHA.")
                        return None
                else:
                    if debug:
                        screenshot_path = f"debug/screenshot_page_{page+1}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        driver.save_screenshot(screenshot_path)
                        st.info(f"Captura de pantalla guardada en: {screenshot_path}")
                        
                        html_path = f"debug/blocked_page_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                        with open(html_path, "w", encoding="utf-8") as f:
                            f.write(driver.page_source)
                        st.info(f"HTML guardado para depuración en: {html_path}")
                    return None
                
            # Verificar si hay resultados
            if "did not match any documents" in driver.page_source:
                st.warning("⚠️ No se encontraron resultados para esta consulta.")
                return None
                
            # Verificar si la página se cargó correctamente
            if len(driver.page_source) < 10000:  # Una página de resultados de Google debería ser más grande
                st.warning("⚠️ La página parece incompleta. Es posible que haya sido bloqueada.")
                if debug:
                    html_path = f"debug/incomplete_page_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(driver.page_source)
                    st.info(f"HTML guardado para depuración en: {html_path}")
                return None
                
            all_html += driver.page_source
            
        except Exception as e:
            st.error(f"❌ Error al procesar la página {page + 1}: {e}")
            continue
        
    return all_html

def clean_text(text):
    """Limpia el texto eliminando caracteres extraños y espacios innecesarios"""
    if not text:
        return ""
    
    # Eliminar caracteres HTML y espacios extra
    text = re.sub(r'\s+', ' ', text)
    text = text.replace('...', '')
    text = text.replace('·', '')
    text = text.replace('…', '')
    text = text.strip()
    
    return text

def extract_linkedin_profiles(html, debug=True):
    """Extrae información de perfiles de LinkedIn del HTML de resultados de Google"""
    soup = BeautifulSoup(html, 'html.parser')
    profiles = []
    
    # Crear directorio de depuración si no existe
    if debug and not os.path.exists("debug"):
        os.makedirs("debug")

    # Intentar diferentes selectores para los resultados de búsqueda
    selectors = [
        'div.g',           # Selector clásico
        'div[data-ved]',   # Selector más reciente
        'div.tF2Cxc',      # Selector alternativo
        'div.hlcw0c'       # Otro selector alternativo
    ]
    
    search_results = []
    for selector in selectors:
        results = soup.select(selector)
        if results:
            st.info(f"Se encontraron {len(results)} resultados con el selector '{selector}'")
            search_results = results
            break
    
    if not search_results:
        st.error("❌ No se encontraron resultados con ningún selector conocido")
        return profiles

    st.info(f"Analizando {len(search_results)} resultados en busca de perfiles de LinkedIn...")
    
    # Guardar todos los enlaces encontrados para depuración
    all_links = []
    
    for i, result in enumerate(search_results):
        try:
            # Extraer el enlace
            link_element = result.find('a')
            if not link_element:
                continue
                
            profile_url = link_element.get('href', '')
            all_links.append(profile_url)
            
            # Verificar si es un perfil de LinkedIn
            if 'linkedin.com/in/' not in profile_url:
                continue
                
            st.info(f"✅ Encontrado perfil de LinkedIn en resultado {i+1}: {profile_url}")

            # Extraer el título
            title_element = result.find('h3')
            if not title_element:
                # Intentar con otros selectores para el título
                title_element = result.select_one('h3')
                if not title_element:
                    st.warning(f"   ⚠️ No se encontró título para el resultado {i+1}")
                    continue
                    
            title_text = title_element.get_text()

            # Extraer nombre, cargo y empresa del título
            name = ""
            position = ""
            company = ""
            
            # El formato suele ser "Nombre - Empresa" o "Nombre | Cargo"
            if ' - ' in title_text:
                parts = title_text.split(' - ', 1)
                name = clean_text(parts[0])
                if len(parts) > 1:
                    # Si la segunda parte es corta, probablemente sea la empresa
                    if len(parts[1]) < 50:
                        company = clean_text(parts[1])
                    else:
                        position = clean_text(parts[1])
            elif '|' in title_text:
                parts = title_text.split('|', 1)
                name = clean_text(parts[0])
                if len(parts) > 1:
                    position = clean_text(parts[1])
            else:
                name = clean_text(title_text)

            # Intentar extraer la descripción
            description_element = result.find('div', class_='VwiC3b')
            if not description_element:
                # Intentar con otros selectores para la descripción
                description_element = result.select_one('div.VwiC3b')
                
            if description_element:
                description_text = description_element.get_text()

                # Extraer cargo de la descripción usando patrones más específicos
                if not position:
                    position_patterns = [
                        r'(?:Senior|Junior|Lead|Principal|Chief|Head|Director|Manager|Specialist|Engineer|Developer|Consultant|Analyst|Coordinator|Associate|Assistant)\s+(?:Talent\s+Acquisition|Recruiter|HR\s+Manager|Technical\s+Recruiter|IT\s+Recruiter|Sourcer)',
                        r'(?:Talent\s+Acquisition|Recruiter|HR\s+Manager|Technical\s+Recruiter|IT\s+Recruiter|Sourcer)\s+(?:Specialist|Manager|Lead|Senior|Junior)',
                        r'(?:Microsoft|Dynamics|Power\s+Platform|Azure|Office\s+365)\s+(?:Specialist|Consultant|Developer|Engineer)',
                        r'(?:RRHH|Recursos\s+Humanos|Selección)\s+(?:Manager|Specialist|Lead|Senior|Junior)',
                    ]
                    
                    for pattern in position_patterns:
                        position_match = re.search(pattern, description_text, re.IGNORECASE)
                        if position_match:
                            position = clean_text(position_match.group(0))
                            break
                
                # Si no encontramos cargo con los patrones, intentamos extraer información de la empresa
                if not company:
                    company_patterns = [
                        r'(?:at|en)\s+([A-Z][a-zA-Z\s&]+?)(?:\.|,|\s|$)',
                        r'(?:Experience:|Experiencia:)\s+([A-Z][a-zA-Z\s&]+?)(?:\.|,|\s|$)',
                    ]
                    
                    for pattern in company_patterns:
                        company_match = re.search(pattern, description_text)
                        if company_match:
                            company = clean_text(company_match.group(1))
                            # Limitar la longitud del nombre de la empresa
                            if len(company) > 30:
                                company = company[:30] + "..."
                            break
                
                # Si todavía no tenemos cargo, intentamos extraerlo de la descripción
                if not position:
                    # Buscamos frases que contengan palabras clave de RRHH
                    hr_keywords = ['recruiter', 'talent acquisition', 'hr manager', 'technical recruiter', 'it recruiter', 'sourcer']
                    sentences = re.split(r'[.!?]', description_text)
                    
                    for sentence in sentences:
                        if any(keyword in sentence.lower() for keyword in hr_keywords):
                            # Extraemos la frase completa pero limitamos su longitud
                            position = clean_text(sentence[:80])
                            if len(sentence) > 80:
                                position += "..."
                            break

            # Limpiar URL de LinkedIn (eliminar parámetros innecesarios)
            parsed_url = urlparse(profile_url)
            clean_url = f"{parsed_url.scheme}://{parsed_url.netloc}{parsed_url.path}"

            profiles.append({
                'name': name,
                'position': position,
                'company': company,
                'profile_url': clean_url
            })
            
        except Exception as e:
            st.error(f"❌ Error al procesar el resultado {i+1}: {e}")
            continue
    
    # Guardar todos los enlaces para depuración
    if debug:
        with open(f"debug/all_links_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt", "w", encoding="utf-8") as f:
            for link in all_links:
                f.write(f"{link}\n")
        st.info(f"📄 Se han guardado todos los enlaces encontrados en debug/all_links_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    
    return profiles

def remove_duplicates(profiles):
    """Elimina perfiles duplicados basados en la URL del perfil"""
    unique_profiles = []
    seen_urls = set()
    
    for profile in profiles:
        if profile['profile_url'] not in seen_urls:
            seen_urls.add(profile['profile_url'])
            unique_profiles.append(profile)
    
    return unique_profiles

def create_linkedin_button(url):
    """Crea un botón de LinkedIn estilizado"""
    return f'<a href="{url}" target="_blank" class="linkedin-btn">🔗 Ver Perfil</a>'

def display_table_view(profiles):
    """Muestra los perfiles en formato de tabla mejorada"""
    # Convertir a DataFrame
    df = pd.DataFrame(profiles)
    
    # Crear columna con botones de LinkedIn
    df['link'] = df['profile_url'].apply(create_linkedin_button)
    
    # Reordenar columnas
    df = df[['name', 'position', 'company', 'link']]
    df.columns = ['Nombre', 'Cargo', 'Empresa', 'Perfil']
    
    # Mostrar tabla con estilo mejorado
    st.markdown("### 📋 Vista de Tabla")
    st.write(df.to_html(escape=False, index=False), unsafe_allow_html=True)

def display_card_view(profiles):
    """Muestra los perfiles en formato de tarjetas"""
    st.markdown("### 📇 Vista de Tarjetas")
    
    # Crear columnas para las tarjetas (2 por fila)
    cols = st.columns(2)
    
    for i, profile in enumerate(profiles):
        with cols[i % 2]:
            st.markdown(f"""
            <div class="profile-card">
                <div class="profile-name">{profile['name']}</div>
                <div class="profile-position">{profile['position']}</div>
                <div class="profile-company">{profile['company']}</div>
                {create_linkedin_button(profile['profile_url'])}
            </div>
            """, unsafe_allow_html=True)

# Interfaz de Streamlit
def main():
    # Header mejorado
    st.markdown("""
    <div class="main-header">
        <h1>🔍 LinkedIn Profile Scraper</h1>
        <p>Encuentra perfiles profesionales de LinkedIn de forma rápida y eficiente</p>
    </div>
    """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Sidebar para configuración
    st.sidebar.header("⚙️ Configuración")
    
    # Entrada de texto para keywords
    default_keywords = 'site:linkedin.com/in recruiter Microsoft Madrid'
    keywords = st.sidebar.text_area(
        "Keywords de búsqueda:",
        value=default_keywords,
        height=100,
        help="Introduce tus términos de búsqueda usando la sintaxis de Google"
    )
    
    # Número de páginas
    num_pages = st.sidebar.slider(
        "Número de páginas a buscar:",
        min_value=1,
        max_value=5,
        value=2,
        help="Más páginas = más resultados, pero también más tiempo"
    )
    
    # Modo headless
    headless_mode = st.sidebar.checkbox(
        "Modo sin ventana (headless)",
        value=False,  # Cambiado a False como en el código original
        help="Desmarca si necesitas resolver CAPTCHAs manualmente"
    )
    
    # Opción de depuración
    debug_mode = st.sidebar.checkbox(
        "Modo depuración",
        value=True,  # Cambiado a True como en el código original
        help="Muestra información adicional para solucionar problemas"
    )
    
    # Botón de búsqueda
    if st.sidebar.button("🚀 Iniciar Búsqueda", type="primary"):
        if not keywords.strip():
            st.sidebar.error("Por favor, introduce algunas keywords")
            return
        
        # Barra de progreso
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # Iniciar búsqueda
        status_text.text("🔧 Configurando navegador...")
        progress_bar.progress(10)
        
        driver = setup_driver(headless=headless_mode)
        if not driver:
            st.error("❌ No se pudo configurar el navegador. Asegúrate de tener Chrome instalado.")
            return
        
        try:
            status_text.text(f"🔍 Buscando en Google: {keywords[:50]}...")
            progress_bar.progress(30)
            
            html = search_google(driver, keywords, num_pages=num_pages, debug=debug_mode, manual_captcha=True)
            
            if html is None:
                st.error("❌ No se pudo completar la búsqueda. Es posible que Google haya bloqueado las solicitudes.")
                return
            
            status_text.text("📊 Extrayendo perfiles...")
            progress_bar.progress(60)
            
            profiles = extract_linkedin_profiles(html, debug=debug_mode)
            
            status_text.text("✅ ¡Búsqueda completada!")
            progress_bar.progress(100)
            
            # Mostrar resultados
            if profiles:
                # Eliminar duplicados
                unique_profiles = remove_duplicates(profiles)
                
                # Mostrar contador de resultados
                st.markdown(f'<div class="result-count">Se encontraron {len(unique_profiles)} perfiles únicos</div>', unsafe_allow_html=True)
                
                # Guardar perfiles en session_state para poder acceder a ellos desde otras funciones
                st.session_state.profiles = unique_profiles
                
                # Opciones de visualización
                view_option = st.radio(
                    "Selecciona el modo de visualización:",
                    ["Tabla", "Tarjetas"],
                    horizontal=True
                )
                
                if view_option == "Tabla":
                    display_table_view(unique_profiles)
                else:
                    display_card_view(unique_profiles)
                
                # Botón para descargar CSV
                df = pd.DataFrame(unique_profiles)
                csv = df.to_csv(index=False, encoding='utf-8-sig')
                st.download_button(
                    label="📥 Descargar CSV",
                    data=csv,
                    file_name=f'linkedin_profiles_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
                    mime='text/csv'
                )
                
            else:
                st.warning("⚠️ No se encontraron perfiles de LinkedIn en los resultados.")
                
                # Guardar el HTML para depuración
                if debug_mode:
                    with open(f"debug_html_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html", "w", encoding="utf-8") as f:
                        f.write(html)
                    st.info("📄 Se ha guardado el HTML para depuración.")
                
        except Exception as e:
            st.error(f"❌ Ocurrió un error: {e}")
            
        finally:
            if driver:
                driver.quit()
    
    # Información adicional
    with st.expander("ℹ️ Cómo usar la aplicación"):
        st.markdown("""
        1. **Introduce tus keywords**: Usa la sintaxis de Google búsqueda avanzada
        2. **Configura el número de páginas**: Más páginas = más resultados
        3. **Modo sin ventana**: Actívalo para ejecución más rápida, desactívalo si hay CAPTCHAs
        4. **Modo depuración**: Actívalo si tienes problemas para obtener más información
        5. **Inicia la búsqueda**: Haz clic en el botón y espera los resultados
        6. **Selecciona el modo de visualización**: Elige entre tabla o tarjetas
        7. **Revisa los resultados**: Haz clic en "🔗 Ver Perfil" para visitar cada perfil
        8. **Descarga los datos**: Exporta los resultados a CSV
        
        **Consejos para evitar CAPTCHAs:**
        - Usa el modo sin ventana desactivado (headless=False) para resolver CAPTCHAs manualmente
        - Reduce el número de páginas a buscar
        - Espera unos minutos entre búsquedas
        - Usa palabras clave más específicas
        
        **Ejemplos de keywords:**
        - `site:linkedin.com/in recruiter Microsoft Madrid`
        - `site:linkedin.com/in ("RRHH" OR "recruiter") ("Power Platform" OR "Microsoft") España`
        - `site:linkedin.com/in "Talent Acquisition" "Tech Recruiter" Barcelona`
        """)

if __name__ == "__main__":
    main()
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
        print(f"Buscando página {page + 1}: {url}")

        try:
            driver.get(url)

            # Esperar más tiempo para que la página cargue completamente
            time.sleep(random.uniform(3, 6))

            # Verificar si hay CAPTCHA
            page_source = driver.page_source.lower()
            if "captcha" in page_source or "unusual traffic" in page_source or "robot" in page_source:
                print("⚠️ Google ha detectado tráfico inusual o ha mostrado un CAPTCHA.")

                if manual_captcha and not driver.execute_script("return document.hidden"):
                    print("🔍 Por favor, resuelve el CAPTCHA manualmente en la ventana del navegador.")
                    print(" Esperando a que se resuelva el CAPTCHA...")

                    # Esperar hasta que el CAPTCHA se resuelva (máximo 5 minutos)
                    max_wait_time = 300 # 5 minutos
                    start_time = time.time()

                    while time.time() - start_time < max_wait_time:
                        time.sleep(5)
                        # Verificar si el CAPTCHA se ha resuelto
                        if "captcha" not in driver.page_source.lower() and "unusual traffic" not in driver.page_source.lower():
                            print("✅ CAPTCHA resuelto. Continuando con la búsqueda...")
                            break

                    # Si después de esperar el CAPTCHA sigue ahí, salimos
                    if "captcha" in driver.page_source.lower() or "unusual traffic" in driver.page_source.lower():
                        print("❌ Tiempo de espera agotado. No se pudo resolver el CAPTCHA.")
                        return None
                else:
                    # No se puede resolver automáticamente: guardar para depuración y salir
                    if debug:
                        screenshot_path = f"debug/screenshot_page_{page+1}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        driver.save_screenshot(screenshot_path)
                        print(f" Captura de pantalla guardada en: {screenshot_path}")

                        html_path = f"debug/blocked_page_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                        with open(html_path, "w", encoding="utf-8") as f:
                            f.write(driver.page_source)
                        print(f" HTML guardado para depuración en: {html_path}")
                    return None

            # Verificar si hay resultados
            if "did not match any documents" in driver.page_source:
                print("⚠️ No se encontraron resultados para esta consulta.")
                return None

            # Verificar si la página se cargó correctamente
            if len(driver.page_source) < 10000: # Una página de resultados de Google debería ser más grande
                print("⚠️ La página parece incompleta. Es posible que haya sido bloqueada.")
                if debug:
                    html_path = f"debug/incomplete_page_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(driver.page_source)
                    print(f" HTML guardado para depuración en: {html_path}")
                return None

            all_html += driver.page_source
            print(f" Página {page + 1} procesada correctamente")

        except Exception as e:
            print(f"❌ Error al procesar la página {page + 1}: {e}")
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
        'div.g', # Selector clásico
        'div[data-ved]', # Selector más reciente
        'div.tF2Cxc', # Selector alternativo
        'div.hlcw0c' # Otro selector alternativo
    ]

    search_results = []
    for selector in selectors:
        results = soup.select(selector)
        if results:
            print(f"Se encontraron {len(results)} resultados con el selector '{selector}'")
            search_results = results
            break

    if not search_results:
        print("❌ No se encontraron resultados con ningún selector conocido")
        return profiles

    print(f"Analizando {len(search_results)} resultados en busca de perfiles de LinkedIn...")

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

            print(f"✅ Encontrado perfil de LinkedIn en resultado {i+1}: {profile_url}")

            # Extraer el título
            title_element = result.find('h3')
            if not title_element:
                # Intentar con otros selectores para el título
                title_element = result.select_one('h3')
                if not title_element:
                    print(f" ⚠️ No se encontró título para el resultado {i+1}")
                    continue

            title_text = title_element.get_text()
            print(f" Título: {title_text}")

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

            description_text = ""
            if description_element:
                description_text = description_element.get_text()
                print(f" Descripción: {description_text[:100]}...")

            # Extraer cargo de la descripción usando patrones más específicos
            if not position and description_text:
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

            # Si no encontramos empresa con los patrones, intentamos extraerla de la descripción
            if not company and description_text:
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
            if not position and description_text:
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
            print(f" ✅ Perfil añadido: {name} - {position} en {company}")

        except Exception as e:
            print(f"❌ Error al procesar el resultado {i+1}: {e}")
            continue

    # Guardar todos los enlaces para depuración
    if debug and all_links:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        debug_path = f"debug/all_links_{timestamp}.txt"
        with open(debug_path, "w", encoding="utf-8") as f:
            for link in all_links:
                f.write(f"{link}\n")
        print(f"📄 Se han guardado todos los enlaces encontrados en {debug_path}")

    return profiles

def remove_duplicates(profiles):
    """Elimina perfiles duplicados basados en la URL del perfil"""
    unique_profiles = []
    seen_urls = set()

    for profile in profiles:
        if profile['profile_url'] not in seen_urls:
            seen_urls.add(profile['profile_url'])
            unique_profiles.append(profile)

    print(f"Se eliminaron {len(profiles) - len(unique_profiles)} perfiles duplicados")
    return unique_profiles

def save_to_csv(profiles, filename=None):
    """Guarda los perfiles en un archivo CSV con timestamp"""
    if not filename:
        filename = f"linkedin_profiles_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['name', 'position', 'company', 'profile_url']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        writer.writeheader()
        for profile in profiles:
            writer.writerow(profile)

    print(f"\n✅ Se han guardado {len(profiles)} perfiles únicos en {filename}")

def main():
    # --- 🔍 CONFIGURA TU CONSULTA AQUÍ ---
    # Primero probemos con una consulta más simple
    keywords_simple = 'site:linkedin.com/in recruiter Microsoft Madrid'

    # Luego intenta con tu consulta completa
    keywords = (
        'site:linkedin.com/in ("RRHH" OR "recruiter" OR "talent acquisition") '
        '("contratando" OR "estamos contratando" OR "hiring" OR "selección") '
        '("Madrid" OR "Comunidad de Madrid") '
        '("Power Platform" OR "desarrollador" OR "Microsoft")'
    )
    # -------------------------------------

    # --- CONFIGURACIÓN PARA ESTA EJECUCIÓN ---
    query_to_test = keywords_simple # Puedes cambiar a 'keywords' para la consulta completa
    headless_mode = False # ¡Importante! Debe ser False para ver el CAPTCHA
    manual_captcha = True # ¡Importante! Debe ser True para esperar tu respuesta
    # -----------------------------------------

    driver = setup_driver(headless=headless_mode)

    try:
        print(f"\n🔎 Realizando búsqueda en Google con:\n{query_to_test}\n")
        print(f"Modo headless: {headless_mode}")
        print(f"Resolución manual de CAPTCHA: {manual_captcha}\n")

        html = search_google(driver, query_to_test, num_pages=2, debug=True, manual_captcha=manual_captcha)

        if html is None:
            print("❌ No se pudo completar la búsqueda. Es posible que Google haya bloqueado las solicitudes.")
            return

        profiles = extract_linkedin_profiles(html, debug=True)
        print(f"\nSe encontraron {len(profiles)} perfiles en total")

        # Eliminar duplicados
        unique_profiles = remove_duplicates(profiles)
        print(f"Se encontraron {len(unique_profiles)} perfiles únicos después de eliminar duplicados")

        if unique_profiles:
            save_to_csv(unique_profiles)
        else:
            print("⚠️ No se encontraron resultados. Intenta ajustar las palabras clave.")

        # Guardar el HTML para depuración
        if not os.path.exists("debug"):
            os.makedirs("debug")
        html_path = f"debug/debug_html_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"📄 Se ha guardado el HTML para depuración en {html_path}.")

    except Exception as e:
        print(f"❌ Ocurrió un error: {e}")
    finally:
        print("\n🔚 Cerrando el navegador. El script ha terminado.")
        # Mantén la ventana abierta unos segundos antes de cerrar para que veas el resultado final
        time.sleep(5)
        try:
            driver.quit()
        except Exception:
            pass

if __name__ == "__main__":
    main()
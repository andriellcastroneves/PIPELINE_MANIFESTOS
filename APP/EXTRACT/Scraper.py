import os
import re
import time
from datetime import datetime, date

from dotenv import load_dotenv

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
    ElementNotInteractableException,
)
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

load_dotenv()

PORTAL_LOGIN_URL = os.getenv("PORTAL_LOGIN_URL")
BASE_URL = os.getenv("PORTAL_BASE_URL")
START_ID = int(os.getenv("START_ID", 700))
WAIT_TIMEOUT = int(os.getenv("WAIT_TIMEOUT", 15))


# ================= DRIVER =================

def create_driver():
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-notifications")
    return webdriver.Chrome(options=options)


# ================= LOGIN =================

def auto_login(driver, wait):
    user = os.getenv("PORTAL_USER")
    password = os.getenv("PORTAL_PASS")

    if not user or not password:
        raise ValueError("PORTAL_USER e PORTAL_PASS precisam estar definidos no .env")

    driver.get(PORTAL_LOGIN_URL)

    user_input = wait.until(EC.presence_of_element_located((By.NAME, "login")))
    pass_input = wait.until(EC.presence_of_element_located((By.NAME, "password")))
    login_button = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']")))

    user_input.clear()
    user_input.send_keys(user)

    pass_input.clear()
    pass_input.send_keys(password)

    login_button.click()

    wait.until(EC.presence_of_element_located((By.CLASS_NAME, "o_web_client")))
    print("Login OK")


# ================= UTILS =================

def get_body_classes(driver):
    return driver.find_element(By.TAG_NAME, "body").get_attribute("class") or ""


def wait_page_ready(driver, wait):
    wait.until(lambda d: "o_web_client" in get_body_classes(d))


def wait_modal_open(driver, wait):
    wait.until(lambda d: "modal-open" in get_body_classes(d))


def wait_modal_closed(driver, wait):
    wait.until(lambda d: "modal-open" not in get_body_classes(d))


def get_rows(driver):
    return driver.find_elements(By.CSS_SELECTOR, ".o_data_row")


def click_row(driver, row):
    driver.execute_script("arguments[0].click();", row)


def close_modal(driver, wait):
    btn = wait.until(EC.element_to_be_clickable((By.CLASS_NAME, "close")))
    driver.execute_script("arguments[0].click();", btn)
    wait_modal_closed(driver, wait)


def ensure_no_modal_open(driver, wait):
    try:
        if "modal-open" in get_body_classes(driver):
            close_modal(driver, wait)
            time.sleep(0.5)
    except Exception:
        pass


def wait_until_rows_expand(driver, wait, previous_count, expected_total=None):
    def cond(d):
        if "modal-open" in get_body_classes(d):
            return False

        current = len(get_rows(d))

        if expected_total is not None:
            return current >= expected_total

        return current > previous_count

    wait.until(cond)


# ================= DATA =================

def get_field_value(driver, name):
    try:
        el = WebDriverWait(driver, WAIT_TIMEOUT).until(
            EC.presence_of_element_located((By.NAME, name))
        )
        return (el.get_attribute("value") or el.text or "").strip()
    except Exception:
        return ""


def extract_modal(driver, manifest_id):
    return {
        "manifest_id": manifest_id,
        "numero_encomenda": get_field_value(driver, "n_encomenda"),
        "sale_order": get_field_value(driver, "sale_order_number"),
        "data_manifesto": get_field_value(driver, "data_gls"),
        "servico": get_field_value(driver, "servico_gls"),
        "volume": get_field_value(driver, "volume_gls"),
        "pais": get_field_value(driver, "pais_gls"),
        "embalador": get_field_value(driver, "resposible_for_out"),
        "tempo_execucao": get_field_value(driver, "time_for_out"),
    }


def signature(record):
    return (
        record.get("manifest_id", ""),
        record.get("numero_encomenda", ""),
        record.get("sale_order", ""),
        record.get("data_manifesto", ""),
    )


# ================= BREAKPOINT POR DATA =================

def get_manifest_date(driver):
    try:
        el = driver.find_element(By.CSS_SELECTOR, ".o_field_date.o_field_widget")
        txt = (el.text or el.get_attribute("textContent") or el.get_attribute("innerText") or "").strip()
        return txt
    except Exception:
        return ""


def parse_date(txt):
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(txt, fmt).date()
        except Exception:
            pass
    return None


def is_today_manifest(driver):
    txt = get_manifest_date(driver)
    parsed = parse_date(txt)
    print(f"DATA: {txt} -> {parsed}")
    return parsed == date.today()


# ================= EXPANSÃO DA LISTA =================

def get_x2m_control_panel(driver):
    return driver.find_element(By.CLASS_NAME, "o_x2m_control_panel")


def get_element_text_or_value(element):
    for attr in ["value", "textContent", "innerText", "title"]:
        value = element.get_attribute(attr)
        if value and value.strip():
            return value.strip()

    text = element.text.strip()
    if text:
        return text

    return ""


def parse_limit(limit_text):
    match = re.search(r"(\d+)", limit_text.replace(".", "").replace(",", ""))
    if not match:
        return None
    return int(match.group(1))


def parse_range(value_text):
    match = re.search(r"(\d+)\s*-\s*(\d+)", value_text)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def find_pager_value_element(driver):
    panel = get_x2m_control_panel(driver)
    elements = panel.find_elements(By.CLASS_NAME, "o_pager_value")
    for el in elements:
        if el.is_displayed():
            return el
    raise NoSuchElementException("Elemento .o_pager_value não encontrado")


def find_pager_limit_element(driver):
    panel = get_x2m_control_panel(driver)
    elements = panel.find_elements(By.CLASS_NAME, "o_pager_limit")
    for el in elements:
        if el.is_displayed():
            return el
    raise NoSuchElementException("Elemento .o_pager_limit não encontrado")


def activate_pager_editor(driver, pager_value_el):
    """
    Tenta ativar a edição do range.
    Em muitos widgets Odoo, o campo editável real vira o active_element após clique.
    """
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", pager_value_el)
    time.sleep(0.2)

    try:
        ActionChains(driver).double_click(pager_value_el).perform()
        time.sleep(0.3)
    except Exception:
        pass

    try:
        driver.execute_script("arguments[0].click();", pager_value_el)
        time.sleep(0.3)
    except Exception:
        pass

    active = driver.switch_to.active_element
    return active


def set_range_via_active_element(driver, active_el, new_value):
    active_el.send_keys(Keys.CONTROL, "a")
    time.sleep(0.1)
    active_el.send_keys(Keys.DELETE)
    time.sleep(0.1)
    active_el.send_keys(new_value)
    time.sleep(0.1)
    active_el.send_keys(Keys.ENTER)


def expand_all_rows(driver, wait):
    panel = get_x2m_control_panel(driver)
    pager_value = find_pager_value_element(driver)
    pager_limit = find_pager_limit_element(driver)

    current_text = get_element_text_or_value(pager_value)
    limit_text = get_element_text_or_value(pager_limit)

    print(f"ANTES: {current_text} / {limit_text}")

    start, end = parse_range(current_text)
    limit = parse_limit(limit_text)
    prev_rows = len(get_rows(driver))

    if limit is None:
        print("Não consegui identificar o limite total. Seguindo sem expandir.")
        return

    if start is None:
        start = 1

    if end == limit:
        print("A lista já está totalmente expandida.")
        ensure_no_modal_open(driver, wait)
        return

    new_value = f"{start}-{limit}"
    print(f"NOVO RANGE: {new_value}")

    success = False

    # tentativa 1: input filho
    try:
        inp = pager_value.find_element(By.TAG_NAME, "input")
        inp.click()
        time.sleep(0.2)
        inp.send_keys(Keys.CONTROL, "a")
        inp.send_keys(Keys.DELETE)
        inp.send_keys(new_value)
        inp.send_keys(Keys.ENTER)
        success = True
    except Exception:
        pass

    # tentativa 2: elemento ativo após clicar/double click no widget
    if not success:
        try:
            active = activate_pager_editor(driver, pager_value)
            set_range_via_active_element(driver, active, new_value)
            success = True
        except (ElementNotInteractableException, Exception):
            pass

    # tentativa 3: JS para editar contenteditable ou input interno oculto
    if not success:
        try:
            driver.execute_script("""
                const el = arguments[0];
                const value = arguments[1];

                const input = el.querySelector('input, textarea');
                if (input) {
                    input.focus();
                    input.value = value;
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
                    input.dispatchEvent(new KeyboardEvent('keyup', { key: 'Enter', bubbles: true }));
                    return;
                }

                if (el.isContentEditable) {
                    el.focus();
                    el.textContent = value;
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    return;
                }

                el.focus();
            """, pager_value, new_value)

            try:
                active = driver.switch_to.active_element
                set_range_via_active_element(driver, active, new_value)
            except Exception:
                pass

            success = True
        except Exception:
            pass

    if not success:
        raise RuntimeError("Não foi possível editar o campo o_pager_value.")

    # clicar numa área neutra do painel para garantir commit da edição
    try:
        driver.execute_script("arguments[0].click();", panel)
    except Exception:
        pass

    ensure_no_modal_open(driver, wait)

    try:
        wait_until_rows_expand(driver, wait, prev_rows, limit)
        print(f"EXPANDIDO PARA {limit}")
    except TimeoutException:
        print("A grade não expandiu no tempo esperado. Seguindo com o que carregou.")

    ensure_no_modal_open(driver, wait)
    time.sleep(1)


# ================= PROCESSAMENTO =================

def process_manifest(driver, wait, manifest_id):
    records = []
    seen = set()

    ensure_no_modal_open(driver, wait)
    expand_all_rows(driver, wait)
    ensure_no_modal_open(driver, wait)

    rows = get_rows(driver)
    print(f"TOTAL LINHAS: {len(rows)}")

    for i in range(len(rows)):
        try:
            rows = get_rows(driver)
            if i >= len(rows):
                break

            row = rows[i]
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", row)
            time.sleep(0.2)

            click_row(driver, row)
            wait_modal_open(driver, wait)
            time.sleep(0.4)

            rec = extract_modal(driver, manifest_id)
            sig = signature(rec)

            if sig not in seen:
                records.append(rec)
                seen.add(sig)
                print(f"Registro {i + 1}/{len(rows)} capturado")
            else:
                print(f"Registro {i + 1}/{len(rows)} duplicado, ignorado")

            close_modal(driver, wait)
            time.sleep(0.2)

        except StaleElementReferenceException:
            print(f"ERRO LINHA {i}: stale element")
            ensure_no_modal_open(driver, wait)

        except Exception as e:
            print(f"ERRO LINHA {i}: {e}")
            ensure_no_modal_open(driver, wait)

    return records


# ================= MAIN =================

def run_scraping():
    driver = create_driver()
    wait = WebDriverWait(driver, WAIT_TIMEOUT)

    all_records = []
    current_id = START_ID

    try:
        auto_login(driver, wait)

        while True:
            print(f"\nID {current_id}")
            driver.get(BASE_URL.format(id=current_id))

            wait_page_ready(driver, wait)
            time.sleep(1)

            today_flag = is_today_manifest(driver)

            records = process_manifest(driver, wait, current_id)
            all_records.extend(records)

            if today_flag:
                print("BREAK - MANIFESTO DE HOJE")
                break

            current_id += 1

    finally:
        driver.quit()

    return all_records
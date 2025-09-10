from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver import ActionChains
from selenium.common.exceptions import NoSuchElementException, TimeoutException
import pandas as pd
import time
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

def limpar_nome_produto(nome):
    """Limpa o nome do produto para comparação consistente"""
    return nome.lower().strip()

def inicializar_navegador():
    logger.info("Iniciando navegador Chrome...")
    driver = webdriver.Chrome()
    driver.maximize_window()
    return driver

def esperar_elemento(driver, by, valor, tempo=10):
    try:
        logger.info(f"Aguardando elemento: {valor}")
        elemento = WebDriverWait(driver, tempo).until(
            EC.presence_of_element_located((by, valor))
        )
        return elemento
    except TimeoutException:
        logger.error(f"Elemento não encontrado: {valor}")
        return None

def coletar_produtos(driver, lista_produtos, pagina_atual, tipo_lista):
    try:
        logger.info(f"Coletando produtos {tipo_lista} da página {pagina_atual}")
        itens = driver.find_elements(By.XPATH, ".//div[@data-testid='product-card::description']")
        logger.info(f"Encontrados {len(itens)} produtos")
        
        for item in itens:
            try:
                nome = item.find_element(By.XPATH, ".//h2[@data-testid='product-card::name']").text
                preco = item.find_element(By.XPATH, ".//p[@data-testid='product-card::price']").text
                lista_produtos.append({
                    'produto': nome,
                    'produto_clean': limpar_nome_produto(nome),
                    'preco': preco,
                    'pagina': pagina_atual
                })
            except NoSuchElementException:
                continue
    except Exception as e:
        logger.error(f"Erro ao coletar produtos: {str(e)}")

def main():
    logger.info("Iniciando processo de coleta de dados...")
    
    # Inicializar listas
    lista_populares = []
    lista_baratos = []
    lista_caros = []
    
    # Configurar navegador
    browser = inicializar_navegador()
    browser.get("https://www.zoom.com.br/")
    
    # Realizar busca
    search_box = esperar_elemento(browser, By.ID, "searchInput")
    search_box.send_keys('iPhone')
    search_box.send_keys(Keys.RETURN)
    logger.info("Busca realizada por: iPhone")
    
    time.sleep(2)
    
    # Fechar popup se existir
    try:
        popup = browser.find_element(By.XPATH, "//span[@class='ModalCampaign_CloseButton__LDTLX']/button")
        popup.click()
        logger.info("Popup fechado")
    except:
        logger.info("Nenhum popup encontrado")
    
    # Configurar quantidade de itens
    items_select = esperar_elemento(browser, By.XPATH, "//select[@data-testid='hits-per-page-select']")
    if items_select:
        items_select.click()
        options = items_select.find_elements(By.XPATH, ".//option")
        options[-1].click()
        logger.info("Quantidade máxima de itens selecionada")
    
    # Loop de coleta
    tipos_lista = ['populares', 'baratos', 'caros']
    for filtro in range(3):
        logger.info(f"Coletando produtos {tipos_lista[filtro]}")
        sort_select = esperar_elemento(browser, By.XPATH, "//select[@data-testid='select-order-by']")
        if sort_select:
            sort_select.click()
            sort_options = sort_select.find_elements(By.XPATH, ".//option")
            sort_options[filtro].click()
            time.sleep(2)
            
            # Coletar produtos da página atual
            if filtro == 0:
                coletar_produtos(browser, lista_populares, 1, "populares")
            elif filtro == 1:
                coletar_produtos(browser, lista_baratos, 1, "baratos")
            else:
                coletar_produtos(browser, lista_caros, 1, "caros")
    
    browser.quit()
    logger.info("Navegador fechado")
    
    # Processar dados
    logger.info("Processando dados coletados...")
    df_populares = pd.DataFrame(lista_populares)
    df_baratos = pd.DataFrame(lista_baratos)
    df_caros = pd.DataFrame(lista_caros)
    
    logger.info(f"Total de produtos encontrados - Populares: {len(df_populares)}, Baratos: {len(df_baratos)}, Caros: {len(df_caros)}")
    
    # Debug print
    logger.info("Colunas disponíveis:")
    logger.info(f"Populares: {df_populares.columns.tolist()}")
    logger.info(f"Baratos: {df_baratos.columns.tolist()}")
    logger.info(f"Caros: {df_caros.columns.tolist()}")

    # Primeiro merge entre populares e baratos
    merge1 = pd.merge(
        df_populares[['produto', 'produto_clean', 'preco']], 
        df_baratos[['produto_clean', 'preco']], 
        on='produto_clean',
        how='inner',
        suffixes=('_populares', '_baratos')
    )
    
    logger.info(f"Produtos após primeiro merge: {len(merge1)}")
    logger.info(f"Colunas após primeiro merge: {merge1.columns.tolist()}")

    # Segundo merge com os caros
    produtos_intersecao = pd.merge(
        merge1,
        df_caros[['produto_clean', 'preco']],
        on='produto_clean',
        how='inner'
    ).rename(columns={
        'preco_populares': 'preco_popular',
        'preco_baratos': 'preco_barato',
        'preco': 'preco_caro'
    })
    
    logger.info(f"Colunas após segundo merge e rename: {produtos_intersecao.columns.tolist()}")

    try:
        # Remover coluna de produto limpo e reorganizar
        produtos_intersecao = produtos_intersecao[[
            'produto',
            'preco_popular',
            'preco_barato',
            'preco_caro'
        ]]
        
        logger.info(f"Produtos na interseção final: {len(produtos_intersecao)}")
    except KeyError as e:
        logger.error(f"Erro ao reorganizar colunas: {str(e)}")
        logger.error(f"Colunas disponíveis: {produtos_intersecao.columns.tolist()}")
        raise

    # Salvar arquivos
    logger.info("Salvando arquivos CSV...")
    df_populares.to_csv('produtos_populares.csv', index=False, encoding='utf-8-sig', sep=";")
    df_baratos.to_csv('produtos_economicos.csv', index=False, encoding='utf-8-sig', sep=";")
    df_caros.to_csv('produtos_premium.csv', index=False, encoding='utf-8-sig', sep=";")
    produtos_intersecao.to_csv('produtos_intersecao.csv', index=False, encoding='utf-8-sig', sep=";")
    
    logger.info("Processo finalizado com sucesso!")

if __name__ == "__main__":
    main()
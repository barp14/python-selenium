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
        for pagina in range(1, 4):  # Coletar das páginas 1, 2 e 3
            logger.info(f"Coletando produtos {tipo_lista} da página {pagina}")
            
            # Se não for a primeira página, navegar para a próxima
            if pagina > 1:
                try:
                    # Tentar encontrar o link da próxima página
                    next_page = WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.XPATH, f"//a[@aria-label='Página {pagina}']"))
                    )
                    
                    # Rolar até o elemento
                    driver.execute_script("arguments[0].scrollIntoView(true);", next_page)
                    time.sleep(1)  # Pequena pausa para a rolagem completar
                    
                    # Tentar clicar usando JavaScript
                    driver.execute_script("arguments[0].click();", next_page)
                    time.sleep(2)  # Aguardar carregamento da página
                except Exception as e:
                    logger.error(f"Erro ao navegar para página {pagina}: {str(e)}")
                    continue

            # Coletar produtos da página atual
            try:
                # Aguardar produtos carregarem
                WebDriverWait(driver, 10).until(
                    EC.presence_of_all_elements_located((By.XPATH, ".//div[@data-testid='product-card::description']"))
                )
                
                # Rolar para cima 
                driver.execute_script("window.scrollTo(0, 0);")
                time.sleep(1)
                
                itens = driver.find_elements(By.XPATH, ".//div[@data-testid='product-card::description']")
                logger.info(f"Encontrados {len(itens)} produtos na página {pagina}")
                
                for item in itens:
                    try:
                        nome = item.find_element(By.XPATH, ".//h2[@data-testid='product-card::name']").text
                        preco = item.find_element(By.XPATH, ".//p[@data-testid='product-card::price']").text
                        lista_produtos.append({
                            'produto': nome,
                            'produto_clean': limpar_nome_produto(nome),
                            'preco': preco,
                            'pagina': pagina
                        })
                    except NoSuchElementException:
                        continue
            except Exception as e:
                logger.error(f"Erro ao coletar produtos da página {pagina}: {str(e)}")
                    
    except Exception as e:
        logger.error(f"Erro ao coletar produtos: {str(e)}")

def coletar_detalhes_produto(driver, produto_nome, produto_preco):
    """Coleta detalhes básicos do produto"""
    try:
        # Fazer busca do produto
        driver.get("https://www.zoom.com.br/")
        search_box = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "searchInput"))
        )
        search_box.clear()
        search_box.send_keys(produto_nome)
        search_box.send_keys(Keys.RETURN)
        time.sleep(2)

        # Encontrar o primeiro produto usando o XPath 
        primeiro_produto = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'hits_wrapper')]//a[contains(@class, 'ProductCard_ProductCard_inner')]"))
        )

        # Coletar nome e preço atual
        nome = primeiro_produto.find_element(By.XPATH, ".//div[@data-testid='product-card::name']").text
        preco_atual = primeiro_produto.find_element(By.XPATH, ".//p[@data-testid='product-card::price']").text

        # Clicar no produto
        primeiro_produto.click()
        time.sleep(2)

        # Coletar especificações do produto
        detalhes = {
            'nome_produto': nome,
            'preco_original': produto_preco,
            'preco_atual': preco_atual
        }

        # Tentar coletar especificações adicionais
        try:
            specs_div = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'SpecificationList')]"))
            )
            
            specs_items = specs_div.find_elements(By.XPATH, ".//div[contains(@class, 'SpecificationItem')]")
            for item in specs_items:
                try:
                    label = item.find_element(By.XPATH, ".//span[1]").text
                    value = item.find_element(By.XPATH, ".//span[2]").text
                    detalhes[label] = value
                except NoSuchElementException:
                    continue
        except:
            logger.warning("Não foi possível encontrar especificações adicionais")

        return detalhes
    except Exception as e:
        logger.error(f"Erro ao coletar detalhes do produto: {str(e)}")
        return None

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
    
    # Encontrar interseção dos três dataframes de uma vez
    produtos_intersecao = pd.merge(
        pd.merge(
            df_populares[['produto', 'produto_clean', 'preco']], 
            df_baratos[['produto_clean', 'preco']], 
            on='produto_clean',
            suffixes=('_popular', '_barato')
        ),
        df_caros[['produto_clean', 'preco']],
        on='produto_clean'
    ).rename(columns={
        'preco': 'preco_caro'
    })

    # Reorganizar e limpar colunas
    produtos_intersecao = produtos_intersecao[[
        'produto',
        'preco_popular',
        'preco_barato', 
        'preco_caro'
    ]]

    logger.info(f"Produtos encontrados na interseção das três listas: {len(produtos_intersecao)}")
    
    # Salvar arquivos
    logger.info("Salvando arquivos CSV...")
    df_populares.to_csv('produtos_populares.csv', index=False, encoding='utf-8-sig', sep=";")
    df_baratos.to_csv('produtos_economicos.csv', index=False, encoding='utf-8-sig', sep=";")
    df_caros.to_csv('produtos_premium.csv', index=False, encoding='utf-8-sig', sep=";")
    produtos_intersecao.to_csv('produtos_intersecao.csv', index=False, encoding='utf-8-sig', sep=";")
    
    logger.info("Processo finalizado com sucesso!")
    
    # Converter preços para float para ordenação
    produtos_intersecao['preco_float'] = produtos_intersecao['preco_popular'].str.replace('R$ ', '').str.replace('.', '').str.replace(',', '.').astype(float)
    
    # Ordenar por preço em ordem decrescente e pegar top 5
    top_5_produtos = produtos_intersecao.sort_values('preco_float', ascending=False).head(5)
    
    # Inicializar navegador para coleta de detalhes
    browser = inicializar_navegador()
    
    # Lista para armazenar detalhes dos produtos
    detalhes_produtos = []
    
    # Coletar detalhes de cada produto do top 5
    for index, produto in top_5_produtos.iterrows():
        logger.info(f"Coletando detalhes do produto: {produto['produto']}")
        
        detalhes = coletar_detalhes_produto(
            browser,
            produto['produto'],
            produto['preco_popular']
        )
        
        if detalhes:
            detalhes_produtos.append(detalhes)
            logger.info(f"Detalhes coletados com sucesso para: {produto['produto']}")
        else:
            logger.error(f"Falha ao coletar detalhes para: {produto['produto']}")
        
        time.sleep(2) 
    
    browser.quit()
    
    # Criar DataFrame com os detalhes
    df_detalhes = pd.DataFrame(detalhes_produtos)
    
    # Salvar detalhes em CSV
    logger.info("Salvando detalhes dos top 5 produtos...")
    df_detalhes.to_csv('top_5_detalhes.csv', index=False, encoding='utf-8-sig', sep=";")
    
if __name__ == "__main__":
    main()
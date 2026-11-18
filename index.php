<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Releia — Histórias que continuam</title>
    <link rel="stylesheet" href="assets/css/global.css">
    <link rel="stylesheet" href="assets/css/index.css">
</head>
</head>
<body>

<div class="app-layout">
    
    <?php require_once 'includes/sidebar.php'; ?>

    <div class="main-wrapper">
        <!-- Topbar de Busca -->
        <header class="topbar">
            <button class="menu-toggle" id="menu-toggle" aria-label="Abrir menu">&#9776;</button>
            
            <section class="search-bar">
                <input type="text" placeholder="Pesquisar livros por título, autor ou tema..." id="search-input">
                <button id="search-button">Pesquisar</button>
            </section>

            <a href="anunciar_livro.php" class="btn-primary">+ Anunciar</a>
        </header>

        <main>
            <!-- Apresentação Institucional -->
            <section class="hero">
                <div>
                    <span class="hero-tag">Sebo Comunitário & Economia Circular</span>
                    <h1>Histórias que continuam na estante de outro leitor.</h1>
                    <p>
                        O <strong>Releia</strong> conecta leitores que querem desapegar de livros já lidos a quem procura sua próxima leitura acadêmica ou literária por um preço justo — com frete calculado direto pelo seu CEP.
                    </p>
                    <div class="hero-actions">
                        <a href="#acervo" class="btn-primary">Explorar Livros</a>
                        <a href="anunciar_livro.php" class="btn-outline">Desapegar de um Livro</a>
                    </div>
                </div>

                <aside class="hero-card">
                    <h3>Por que usar o Releia?</h3>
                    <p style="font-size: 0.92rem; color: var(--text-muted);">
                        Cada exemplar anuncia seu estado real de conservação e a cidade de origem, tornando o envio mais rápido, barato e transparente.
                    </p>
                    <div class="hero-stats">
                        <div class="stat">
                            <strong>100%</strong>
                            <span>Direto entre leitores</span>
                        </div>
                        <div class="stat">
                            <strong>ViaCEP</strong>
                            <span>Frete regional inteligente</span>
                        </div>
                    </div>
                </aside>
            </section>

            <!-- Carrossel / Slide de Livros -->
            <section class="carousel-section" id="acervo">
                <div class="carousel-header">
                    <div>
                        <h2>Recém-chegados ao acervo</h2>
                        <p>Deslize para conferir os exemplares disponíveis agora</p>
                    </div>
                    <div class="carousel-controls">
                        <button class="slide-btn" onclick="moverSlide(-1)" aria-label="Anterior">&#8592;</button>
                        <button class="slide-btn" onclick="moverSlide(1)" aria-label="Próximo">&#8594;</button>
                    </div>
                </div>

                <div class="books-slider" id="books-slider">
                    
                    <article class="book-card">
                        <img src="https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?auto=format&fit=crop&w=400&q=80" alt="Capa do livro" class="book-cover">
                        <span class="badge badge-seminovo">Seminovo</span>
                        <h3 class="book-title">Entendendo Algoritmos</h3>
                        <p class="book-author">Aditya Y. Bhargava</p>
                        <p class="book-location">📍 Belém - PA</p>
                        <div class="book-footer">
                            <span class="book-price">R$ 45,00</span>
                            <button class="btn-add" onclick="adicionarAoCarrinho('Entendendo Algoritmos', 45.00, 'PA')">+ Carrinho</button>
                        </div>
                    </article>

                    <article class="book-card">
                        <img src="https://images.unsplash.com/photo-1512820790803-83ca734da794?auto=format&fit=crop&w=400&q=80" alt="Capa do livro" class="book-cover">
                        <span class="badge badge-usado">Com marcas de uso</span>
                        <h3 class="book-title">Duna</h3>
                        <p class="book-author">Frank Herbert</p>
                        <p class="book-location">📍 Ananindeua - PA</p>
                        <div class="book-footer">
                            <span class="book-price">R$ 38,90</span>
                            <button class="btn-add" onclick="adicionarAoCarrinho('Duna', 38.90, 'PA')">+ Carrinho</button>
                        </div>
                    </article>

                    <article class="book-card">
                        <img src="https://images.unsplash.com/photo-1589829085413-56de8ae18c73?auto=format&fit=crop&w=400&q=80" alt="Capa do livro" class="book-cover">
                        <span class="badge badge-novo">Novo</span>
                        <h3 class="book-title">Código Limpo</h3>
                        <p class="book-author">Robert C. Martin</p>
                        <p class="book-location">📍 São Paulo - SP</p>
                        <div class="book-footer">
                            <span class="book-price">R$ 62,00</span>
                            <button class="btn-add" onclick="adicionarAoCarrinho('Código Limpo', 62.00, 'SP')">+ Carrinho</button>
                        </div>
                    </article>

                    <article class="book-card">
                        <img src="https://images.unsplash.com/photo-1543002588-bfa74002ed7e?auto=format&fit=crop&w=400&q=80" alt="Capa do livro" class="book-cover">
                        <span class="badge badge-seminovo">Seminovo</span>
                        <h3 class="book-title">O Hobbit</h3>
                        <p class="book-author">J.R.R. Tolkien</p>
                        <p class="book-location">📍 Belém - PA</p>
                        <div class="book-footer">
                            <span class="book-price">R$ 29,50</span>
                            <button class="btn-add" onclick="adicionarAoCarrinho('O Hobbit', 29.50, 'PA')">+ Carrinho</button>
                        </div>
                    </article>

                    <article class="book-card">
                        <img src="https://images.unsplash.com/photo-1532012197267-da84d127e765?auto=format&fit=crop&w=400&q=80" alt="Capa do livro" class="book-cover">
                        <span class="badge badge-seminovo">Seminovo</span>
                        <h3 class="book-title">Arquitetura Limpa</h3>
                        <p class="book-author">Robert C. Martin</p>
                        <p class="book-location">📍 Curitiba - PR</p>
                        <div class="book-footer">
                            <span class="book-price">R$ 54,00</span>
                            <button class="btn-add" onclick="adicionarAoCarrinho('Arquitetura Limpa', 54.00, 'PR')">+ Carrinho</button>
                        </div>
                    </article>

                </div>
            </section>

            <!-- Como Funciona -->
            <section class="how-it-works" id="como-funciona">
                <div class="section-inner">
                    <div class="section-center">
                        <h2>Como o Releia funciona</h2>
                        <p>Um fluxo simples pensado tanto para quem quer liberar espaço na estante quanto para quem busca novos títulos.</p>
                    </div>

                    <div class="steps-grid">
                        <div class="step-card">
                            <div class="step-number">1</div>
                            <h3>Cadastre seu Perfil</h3>
                            <p>Crie sua conta de leitor informando seu CEP. É ele que define a origem dos seus anúncios e facilita suas compras.</p>
                        </div>

                        <div class="step-card">
                            <div class="step-number">2</div>
                            <h3>Anuncie ou Escolha</h3>
                            <p>Publique livros informando o estado de conservação real ou adicione exemplares de outros leitores ao seu carrinho.</p>
                        </div>

                        <div class="step-card">
                            <div class="step-number">3</div>
                            <h3>Frete Automático por CEP</h3>
                            <p>No carrinho, consultamos seu CEP em tempo real para calcular o envio local, estadual ou nacional e fechar o pedido.</p>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Banner Chamada -->
            <section class="future-banner">
                <div class="banner-box">
                    <div>
                        <h2>Pronto para dar destino aos seus livros?</h2>
                        <p>
                            Cadastre-se como leitor para anunciar seus exemplares ou montar seu primeiro pedido. Em breve, nosso <strong>Curador Literário com IA</strong> recomendará títulos do acervo com base nos seus gostos!
                        </p>
                    </div>
                    <a href="cadastro_cliente.php" class="btn-terracotta">Criar Conta de Leitor</a>
                </div>
            </section>
        </main>

        <footer>
            Releia &copy; 2026 — Histórias que continuam. Todos os direitos reservados.
        </footer>
    </div>
</div>

<script src="js/global.js"></script>
<script>
    // Controle do Carrossel / Slide
    function moverSlide(direcao) {
        const slider = document.getElementById('books-slider');
        slider.scrollBy({ left: direcao * 280, behavior: 'smooth' });
    }

    // Adicionar ao Carrinho (localStorage)
    function adicionarAoCarrinho(titulo, preco, ufOrigem) {
        const carrinho = JSON.parse(localStorage.getItem('releia_carrinho')) || [];
        carrinho.push({ titulo, preco, ufOrigem });
        localStorage.setItem('releia_carrinho', JSON.stringify(carrinho));
        if (typeof atualizarContadorTopbar === 'function') {
            atualizarContadorTopbar();
        }
        alert(`"${titulo}" foi adicionado ao seu carrinho!`);
    }

    // Filtro da Barra de Pesquisa
    const searchInput = document.getElementById('search-input');
    const searchButton = document.getElementById('search-button');

    function filtrarLivros() {
        const termo = searchInput.value.toLowerCase().trim();
        document.querySelectorAll('.book-card').forEach(card => {
            card.style.display = card.innerText.toLowerCase().includes(termo) ? 'flex' : 'none';
        });
    }

    searchInput.addEventListener('input', filtrarLivros);
    searchButton.addEventListener('click', (e) => {
        e.preventDefault();
        filtrarLivros();
        document.getElementById('acervo')?.scrollIntoView({ behavior: 'smooth' });
    });
</script>
</body>
</html>
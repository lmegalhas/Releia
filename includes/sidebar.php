<?php
$paginaAtual = basename($_SERVER['PHP_SELF']);
?>
<aside class="sidebar" id="sidebar">
    <div class="sidebar-header">
        <a href="index.php" class="logo">
            <img src="assets/images/logo.png" alt="Releia">
        </a>
        <button class="close-sidebar" id="close-sidebar" aria-label="Fechar menu">&times;</button>
    </div>

    <nav class="sidebar-nav">
        <span class="nav-label">Explorar</span>
        <a href="index.php" class="<?= $paginaAtual === 'index.php' ? 'active' : '' ?>">Início</a>
        <a href="index.php#acervo">Acervo de Livros</a>
        <a href="index.php#como-funciona">Como Funciona</a>

        <span class="nav-label">Comunidade</span>
        <a href="carrinho.php" class="<?= $paginaAtual === 'carrinho.php' ? 'active' : '' ?>">
            Carrinho <span class="cart-badge" id="cart-count">0</span>
        </a>
    </nav>

    <!-- Botões de Entrar e Cadastrar na Sidebar -->
    <div class="sidebar-footer">
        <div class="sidebar-auth">
            <a href="login.php" class="btn-outline">Entrar</a>
            <a href="cadastro_cliente.php" class="btn-primary">Cadastrar</a>
        </div>
    </div>
</aside>
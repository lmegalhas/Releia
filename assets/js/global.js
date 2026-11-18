// Banco de Dados Simulado de Produtos
const products = [
  {
    id: 1,
    name: "Granola Artesanal Mel & Castanhas",
    category: "Grãos & Cereais",
    weight: "250g",
    price: 18.90,
    image: "https://images.unsplash.com/photo-1517093728432-a0440f8d45af?auto=format&fit=crop&w=600&q=80",
    description: "Aveia em flocos grossos torrada lentamente com mel silvestre, castanha-do-pará, amêndoas e sementes de girassol."
  },
  {
    id: 2,
    name: "Chá de Camomila & Erva-Doce",
    category: "Chás & Ervas",
    weight: "50g (granel)",
    price: 14.50,
    image: "https://images.unsplash.com/photo-1597481499750-3e6b22637e12?auto=format&fit=crop&w=600&q=80",
    description: "Flores inteiras de camomila orgânica combinadas com sementes frescas de erva-doce. Ideal para relaxamento."
  },
  {
    id: 3,
    name: "Castanha-do-Pará Inteira",
    category: "Oleaginosas",
    weight: "200g",
    price: 24.90,
    image: "https://images.unsplash.com/photo-1599599810769-bcde5a160d32?auto=format&fit=crop&w=600&q=80",
    description: "Colhida de forma sustentável na Amazônia. Rica em selênio, gorduras boas e antioxidantes naturais."
  },
  {
    id: 4,
    name: "Spirulina Azul em Pó Pura",
    category: "Suplementos",
    weight: "100g",
    price: 42.00,
    image: "https://images.unsplash.com/photo-1615485290382-441e4d049cb5?auto=format&fit=crop&w=600&q=80",
    description: "Superalimento rico em proteínas vegetais, ferro e vitaminas do complexo B para vitaminas e smoothies."
  },
  {
    id: 5,
    name: "Sabonete Vegetal Argila Verde & Alecrim",
    category: "Cosméticos Naturais",
    weight: "110g",
    price: 16.00,
    image: "https://images.unsplash.com/photo-1600857544200-b2f666a9a2ec?auto=format&fit=crop&w=600&q=80",
    description: "Produzido por saponificação a frio com óleos vegetais puros e óleo essencial de alecrim. Controle natural de oleosidade."
  },
  {
    id: 6,
    name: "Quinoa Real Tricolor",
    category: "Grãos & Cereais",
    weight: "300g",
    price: 19.90,
    image: "https://images.unsplash.com/photo-1586201375761-83865001e31c?auto=format&fit=crop&w=600&q=80",
    description: "Fonte completa de aminoácidos essenciais, sem glúten e de fácil digestão para saladas e acompanhamentos."
  },
  {
    id: 7,
    name: "Chá Verde Matcha Orgânico",
    category: "Chás & Ervas",
    weight: "40g",
    price: 36.50,
    image: "https://images.unsplash.com/photo-1582793988951-9aed5509eb97?auto=format&fit=crop&w=600&q=80",
    description: "Folhas jovens de chá verde moídas em moinho de pedra. Energia limpa e foco sem picos de ansiedade."
  },
  {
    id: 8,
    name: "Óleo de Coco Extra Virgem",
    category: "Cosméticos Naturais",
    weight: "200ml",
    price: 28.90,
    image: "https://images.unsplash.com/photo-1590439471364-192aa70c0b53?auto=format&fit=crop&w=600&q=80",
    description: "Prensado a frio e não refinado. Versátil para uso culinário ou hidratação profunda de pele e cabelos."
  }
];

// Estado da Aplicação
let cart = [];
let currentCategory = "todos";
let searchQuery = "";
let discountApplied = false;

// Elementos do DOM
const productsGrid = document.getElementById("products-grid");
const categoryButtons = document.querySelectorAll(".filter-btn");
const searchInput = document.getElementById("search-input");
const cartCountEl = document.getElementById("cart-count");
const cartItemsEl = document.getElementById("cart-items");
const cartSubtotalEl = document.getElementById("cart-subtotal");
const cartDiscountEl = document.getElementById("cart-discount");
const discountRowEl = document.getElementById("discount-row");
const cartTotalEl = document.getElementById("cart-total");

// Formatação de Moeda
const formatBRL = (value) =>
  value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

// Exibir Notificação Toast
function showToast(message) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 2800);
}

// Renderizar Produtos
function renderProducts() {
  const filtered = products.filter((product) => {
    const matchesCategory =
      currentCategory === "todos" || product.category === currentCategory;
    const matchesSearch = product.name
      .toLowerCase()
      .includes(searchQuery.toLowerCase());
    return matchesCategory && matchesSearch;
  });

  if (filtered.length === 0) {
    productsGrid.innerHTML = `<p style="grid-column: 1/-1; text-align: center; color: var(--text-muted);">Nenhum produto encontrado para sua busca.</p>`;
    return;
  }

  productsGrid.innerHTML = filtered
    .map(
      (product) => `
      <article class="product-card">
        <div class="product-img-wrap" onclick="openProductModal(${product.id})">
          <img src="${product.image}" alt="${product.name}" loading="lazy" />
          <span class="product-cat-tag">${product.category}</span>
        </div>
        <div class="product-info">
          <h3 class="product-title" onclick="openProductModal(${product.id})">${product.name}</h3>
          <span class="product-weight">${product.weight}</span>
          <div class="product-footer">
            <span class="product-price">${formatBRL(product.price)}</span>
            <button class="btn-add-cart" onclick="addToCart(${product.id})">
              <i class="fa-solid fa-plus"></i> Adicionar
            </button>
          </div>
        </div>
      </article>
    `
    )
    .join("");
}

// Filtros de Categoria
categoryButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    categoryButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentCategory = btn.dataset.category;
    renderProducts();
  });
});

// Busca em Tempo Real
searchInput.addEventListener("input", (e) => {
  searchQuery = e.target.value;
  renderProducts();
});

// Modal de Detalhes do Produto
const productModal = document.getElementById("product-modal");
const modalBody = document.getElementById("modal-body");

function openProductModal(id) {
  const product = products.find((p) => p.id === id);
  if (!product) return;

  modalBody.innerHTML = `
    <div class="modal-body-grid">
      <img src="${product.image}" alt="${product.name}" />
      <div>
        <span class="tag-pill">${product.category}</span>
        <h3 style="font-size: 1.5rem; margin-bottom: 8px;">${product.name}</h3>
        <p style="color: var(--text-muted); font-size: 0.9rem; margin-bottom: 12px;">Peso/Volume: ${product.weight}</p>
        <p style="margin-bottom: 20px;">${product.description}</p>
        <div style="font-size: 1.4rem; font-weight: 700; color: var(--primary-dark); margin-bottom: 16px;">
          ${formatBRL(product.price)}
        </div>
        <button class="btn btn-primary btn-full" onclick="addToCart(${product.id}); closeProductModal();">
          <i class="fa-solid fa-basket-shopping"></i> Adicionar à Cesta
        </button>
      </div>
    </div>
  `;
  productModal.classList.remove("hidden");
}

function closeProductModal() {
  productModal.classList.add("hidden");
}

document.getElementById("close-product-modal").addEventListener("click", closeProductModal);
document.getElementById("close-modal-backdrop").addEventListener("click", closeProductModal);

// Lógica do Carrinho
function addToCart(id) {
  const product = products.find((p) => p.id === id);
  const existing = cart.find((item) => item.id === id);

  if (existing) {
    existing.qty += 1;
  } else {
    cart.push({ ...product, qty: 1 });
  }

  updateCartUI();
  showToast(`"${product.name}" adicionado à cesta!`);
}

function changeQty(id, delta) {
  const item = cart.find((i) => i.id === id);
  if (!item) return;

  item.qty += delta;
  if (item.qty <= 0) {
    cart = cart.filter((i) => i.id !== id);
  }
  updateCartUI();
}

function updateCartUI() {
  const totalItems = cart.reduce((acc, item) => acc + item.qty, 0);
  cartCountEl.textContent = totalItems;

  if (cart.length === 0) {
    cartItemsEl.innerHTML = `<p style="text-align: center; color: var(--text-muted); margin-top: 40px;">Sua cesta está vazia.</p>`;
  } else {
    cartItemsEl.innerHTML = cart
      .map(
        (item) => `
        <div class="cart-item">
          <img src="${item.image}" alt="${item.name}" />
          <div class="cart-item-info">
            <h4>${item.name}</h4>
            <span style="font-size: 0.85rem; color: var(--text-muted);">${formatBRL(item.price)}</span>
            <div class="qty-controls">
              <button class="qty-btn" onclick="changeQty(${item.id}, -1)">-</button>
              <span>${item.qty}</span>
              <button class="qty-btn" onclick="changeQty(${item.id}, 1)">+</button>
            </div>
          </div>
          <strong>${formatBRL(item.price * item.qty)}</strong>
        </div>
      `
      )
      .join("");
  }

  const subtotal = cart.reduce((acc, item) => acc + item.price * item.qty, 0);
  const discount = discountApplied ? subtotal * 0.1 : 0;
  const total = subtotal - discount;

  cartSubtotalEl.textContent = formatBRL(subtotal);
  if (discountApplied && subtotal > 0) {
    discountRowEl.classList.remove("hidden");
    cartDiscountEl.textContent = `- ${formatBRL(discount)}`;
  } else {
    discountRowEl.classList.add("hidden");
  }
  cartTotalEl.textContent = formatBRL(total);
}

// Abrir / Fechar Gaveta do Carrinho
const cartDrawer = document.getElementById("cart-drawer");
document.getElementById("open-cart-btn").addEventListener("click", () => {
  cartDrawer.classList.remove("hidden");
});
document.getElementById("close-cart-btn").addEventListener("click", () => {
  cartDrawer.classList.add("hidden");
});
document.getElementById("close-cart-backdrop").addEventListener("click", () => {
  cartDrawer.classList.add("hidden");
});

// Cupom de Desconto
document.getElementById("apply-coupon-btn").addEventListener("click", () => {
  const code = document.getElementById("coupon-input").value.trim().toUpperCase();
  const msg = document.getElementById("coupon-msg");

  if (code === "BEMVINDO10") {
    discountApplied = true;
    msg.textContent = "Cupom BEMVINDO10 aplicado (10% OFF)!";
    msg.style.color = "var(--primary)";
    updateCartUI();
  } else {
    msg.textContent = "Cupom inválido. Tente BEMVINDO10.";
    msg.style.color = "var(--accent)";
  }
});

// Copiar Cupom no Topo
document.getElementById("copy-coupon-top").addEventListener("click", () => {
  navigator.clipboard.writeText("BEMVINDO10");
  showToast("Cupom BEMVINDO10 copiado!");
});

// Finalizar Pedido
document.getElementById("checkout-btn").addEventListener("click", () => {
  if (cart.length === 0) {
    showToast("Adicione produtos à cesta antes de finalizar.");
    return;
  }
  cart = [];
  discountApplied = false;
  document.getElementById("coupon-input").value = "";
  document.getElementById("coupon-msg").textContent = "";
  updateCartUI();
  cartDrawer.classList.add("hidden");
  showToast("🌿 Pedido realizado com sucesso! Obrigado por comprar na Terra Viva.");
});

// Menu Mobile
document.getElementById("mobile-menu-btn").addEventListener("click", () => {
  document.getElementById("mobile-menu").classList.toggle("hidden");
});

// Newsletter
document.getElementById("newsletter-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const email = document.getElementById("newsletter-email").value;
  document.getElementById("newsletter-feedback").textContent = `Obrigado! ${email} cadastrado com sucesso.`;
  e.target.reset();
});

// Inicialização
renderProducts();
updateCartUI();
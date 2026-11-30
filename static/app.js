
const $ = (id) => document.getElementById(id);

const money = (value) =>
  Number(value || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL"
  });

async function api(url, data) {
  const options = data
    ? {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data)
      }
    : {};

  const response = await fetch(url, options);
  const result = await response.json();

  if (!response.ok) {
    throw new Error(result.error || "Erro na operação.");
  }

  return result;
}

function notice(message) {
  $("notice").textContent = message;
}

async function refreshWallet() {
  try {
    const wallet = await api("/api/wallet");

    $("balance").textContent = money(wallet.balance);
    $("userId").textContent = wallet.user_id;

    const area = $("transactions");

    if (!wallet.transactions.length) {
      area.textContent = "Nenhuma movimentação ainda.";
      area.className = "empty";
      return;
    }

    area.className = "";

    area.innerHTML = wallet.transactions.map((item) => `
      <div class="tx">
        <div>
          <strong>${item.kind}</strong>
          <small>${item.status} • ${item.description}</small>
        </div>
        <strong>${money(item.amount_cents / 100)}</strong>
      </div>
    `).join("");
  } catch (error) {
    notice(error.message);
  }
}

$("depositAmount").addEventListener("input", () => {
  const amount = Number($("depositAmount").value || 0);
  $("depositCalc").textContent =
    "Você receberia: " + money(Math.max(0, amount - 5)) +
    " após a taxa fictícia.";
});

$("withdrawAmount").addEventListener("input", () => {
  const amount = Number($("withdrawAmount").value || 0);
  $("withdrawCalc").textContent =
    "Taxa: " + money(amount * 0.20) +
    " • Líquido: " + money(amount * 0.80);
});

$("depositBtn").addEventListener("click", async () => {
  try {
    const amount = $("depositAmount").value;
    const result = await api("/api/demo/deposit", { amount });

    notice(result.message + " Crédito: " + money(result.credited));
    $("depositAmount").value = "";
    await refreshWallet();
  } catch (error) {
    notice(error.message);
  }
});

$("withdrawBtn").addEventListener("click", async () => {
  try {
    const amount = $("withdrawAmount").value;
    const pix_key = $("pixKey").value;

    const result = await api("/api/withdraw", {
      amount,
      pix_key
    });

    notice(result.message);
    $("withdrawAmount").value = "";
    $("pixKey").value = "";
    await refreshWallet();
  } catch (error) {
    notice(error.message);
  }
});

$("refreshBtn").addEventListener("click", refreshWallet);

refreshWallet();

const servidor = document.getElementById("servidor");
const token = document.getElementById("token");
const resposta = document.getElementById("resposta");

(async () => {
    const dados = await chrome.storage.local.get(["servidor", "token"]);
    if (dados.servidor) servidor.value = dados.servidor;
    if (dados.token) token.value = dados.token;
})();

document.getElementById("salvar").addEventListener("click", async () => {
    const endereco = servidor.value.replace(/\/+$/, "");
    const chave = token.value.trim();
    await chrome.storage.local.set({ servidor: endereco, token: chave });

    resposta.replaceChildren();
    const el = document.createElement("div");
    el.className = "aviso";

    // Salvar e uma coisa; funcionar e outra. Testar agora evita descobrir o
    // token errado so na hora de enviar um curso inteiro.
    try {
        const r = await fetch(`${endereco}/api/projects`, {
            headers: { "Authorization": `Bearer ${chave}` }
        });
        el.dataset.tom = r.ok ? "ok" : "erro";
        if (r.ok) {
            el.textContent = "Salvo. O vTower respondeu.";
        } else if (r.status === 401) {
            el.textContent = "Salvo, mas o token foi recusado. Copie de novo da aba Ajustes.";
        } else {
            el.textContent = `Salvo, mas o vTower respondeu ${r.status}.`;
        }
    } catch {
        el.dataset.tom = "erro";
        el.textContent = "Salvo, mas não consegui falar com o vTower. Ele está aberto?";
    }
    resposta.append(el);
});

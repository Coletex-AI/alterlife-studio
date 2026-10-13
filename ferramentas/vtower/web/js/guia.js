import { icon } from "./icones.js";

export function montarGuia(destino) {
    destino.innerHTML = `
        <div class="page-heading">
            <div>
                <h1>Da descoberta à preservação.</h1>
                <p>O funcionamento real do vTower, explicado em quatro etapas fundamentais.</p>
            </div>
        </div>

        <div class="guide-grid">
            <article>
                <span class="guide-number">01</span>
                ${icon("library", 24)}
                <h2>Capture uma coleção</h2>
                <p>Adicione um link direto de curso (Hotmart ou YouTube) em Preferências ou capture automaticamente pela extensão do navegador.</p>
            </article>

            <article>
                <span class="guide-number">02</span>
                ${icon("download", 24)}
                <h2>Guarde no seu disco</h2>
                <p>As aulas entram na fila e são baixadas com integridade na sua pasta local configurada, com múltiplos workers simultâneos.</p>
            </article>

            <article>
                <span class="guide-number">03</span>
                ${icon("cloud", 24)}
                <h2>Preserve na nuvem</h2>
                <p>A cópia é enviada ao destino remoto configurado (Google Drive, OneDrive, etc. via rclone) com verificação de hash SHA-256.</p>
            </article>

            <article>
                <span class="guide-number">04</span>
                ${icon("disk", 24)}
                <h2>Organize seu espaço</h2>
                <p>Após a verificação da cópia na nuvem, você pode liberar a cópia do disco com 1 clique e manter o acervo protegido na nuvem.</p>
            </article>
        </div>

        <div style="border: 1px solid var(--line); border-radius: 12px; background: var(--surface); padding: 28px; box-shadow: 0 2px 6px rgba(0,0,0,0.02);">
            <h2 style="font-size: 18px; margin-bottom: 12px; color: var(--ink);">Soberania do Conhecimento</h2>
            <p style="font-size: 13px; line-height: 1.7; margin-bottom: 10px;">
                O vTower garante que o conteúdo que você comprou e tem direito de assistir permaneça acessível, organizado e protegido contra perda de acesso ou alterações na plataforma de origem.
            </p>
            <p style="font-size: 13px; line-height: 1.7;">
                Todos os downloads utilizam o motor nativo Python com resolução automática de tokens e segmentação HLS, garantindo alta velocidade e visualização em tempo real.
            </p>
        </div>
    `;
}

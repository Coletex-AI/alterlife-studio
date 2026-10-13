// Traducao de estado do item para as duas celulas de posse.
// Sai direto da maquina de estados do backend e nao pode divergir dela:
// backend/tests/test_posse.py falha se algum estado ficar de fora.

const MAPA = {
    "pending":         {"disco": false, "nuvem": false},
    "downloading":     {"disco": false, "nuvem": false},
    "downloaded":      {"disco": true,  "nuvem": false},
    "uploading":       {"disco": true,  "nuvem": false},
    "archived":        {"disco": true,  "nuvem": true},
    "archived_remoto": {"disco": false, "nuvem": true},
    "failed":          {"disco": false, "nuvem": false}
};

const ROTULOS = {
    "pending": "na fila",
    "downloading": "baixando",
    "downloaded": "no disco",
    "uploading": "subindo",
    "archived": "disco e nuvem",
    "archived_remoto": "só na nuvem",
    "failed": "falhou"
};

export const ESTADOS_ATIVOS = new Set(["downloading", "uploading"]);

export function posseDe(estado) {
    return MAPA[estado] ?? { disco: false, nuvem: false };
}

export function rotuloPosse(estado) {
    return ROTULOS[estado] ?? estado;
}

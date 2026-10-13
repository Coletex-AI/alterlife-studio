# Ferramentas open source para download de vídeos (YouTube, Hotmart e múltiplos sites)

## Visão geral

Este documento apresenta uma análise de ferramentas open source disponíveis no GitHub para download de vídeos de plataformas como YouTube, Hotmart e dezenas/centenas de outros sites populares.
O foco é em projetos que podem ser clonados, estudados ou integrados em fluxos de automação, aplicações web, dashboards e jogos, especialmente para desenvolvedores que já trabalham com Python, JavaScript e ecossistemas modernos.

## Núcleo CLI: yt-dlp e youtube-dl

Ferramentas de linha de comando são a base técnica da maioria dos projetos de download de vídeo, pois oferecem suporte a muitos sites e permitem automação fácil.
As duas principais são **yt-dlp** e **youtube-dl**, ambas mantidas como projetos open source.

### yt-dlp/yt-dlp

- Projeto: `yt-dlp/yt-dlp`.
- Descrição: downloader de áudio/vídeo em linha de comando, com foco em alta compatibilidade e recursos avançados, suportando milhares de sites (YouTube, TikTok, Twitter/X, Instagram, Facebook, etc.).[^1]
- Características relevantes:
  - Suporte extensivo a diferentes plataformas de vídeo e áudio.
  - Opções para escolher formato de saída (MP4, MKV, WebM, MP3, etc.), qualidade e codecs.
  - Suporte a playlists, canais, legendas, thumbnails e metadados.
  - Possibilidade de integração em scripts Python ou chamadas via subprocess em qualquer linguagem.

### ytdl-org/youtube-dl

- Projeto: `ytdl-org/youtube-dl`.[^2]
- Descrição: ferramenta clássica de linha de comando para baixar vídeos de YouTube e outros sites; muitas GUIs e wrappers foram construídos em cima dela.
- Características relevantes:
  - Amplo suporte a sites de vídeo, embora parte do ecossistema tenha migrado para yt-dlp devido a atualizações mais frequentes.
  - Compatível com Python e de fácil integração em scripts.
  - Documentação consolidada e inúmeros tutoriais na comunidade.

## Aplicações desktop com interface gráfica (multi-site)

Diversos projetos oferecem uma GUI (interface gráfica) amigável, geralmente como camadas em cima de yt-dlp ou youtube-dl, facilitando o uso por usuários finais e ao mesmo tempo servindo como referência de arquitetura para desenvolvedores.

### aandrew-me/ytDownloader

- Projeto: `aandrew-me/ytDownloader`.[^3]
- Descrição: aplicativo desktop para baixar áudio e vídeo de "centenas de sites".
- Características técnicas:
  - Construído com tecnologias web (tipicamente Electron/Node), permitindo customização para quem trabalha com JavaScript.
  - Suporta múltiplas plataformas, incluindo YouTube e outras redes sociais.
  - Interface com opções de seleção de formato e qualidade.

### antonio-orionus/Arroxy

- Projeto: `antonio-orionus/Arroxy`.[^4]
- Descrição: GUI open source baseada em yt-dlp, focada em ser um downloader de YouTube e mais de 2000 sites, disponível para Windows, macOS e Linux.
- Características técnicas:
  - Usa yt-dlp como backend, herdando suporte a 4K, 1080p60, HDR, playlists, canais e legendas.
  - Interface que permite escolher resoluções, formatos e tipos de conteúdo (vídeo, áudio, legendas).
  - Código fonte útil para entender como encapsular yt-dlp em uma GUI multiplataforma.

### nexmoe/VidBee

- Projeto: `nexmoe/VidBee`.[^5]
- Descrição: aplicativo para baixar e organizar vídeos e áudios de mais de 1000 sites (YouTube, TikTok, Instagram, Twitter, Facebook, Twitch, Bilibili etc.), com foco em transcrições pesquisáveis.
- Características técnicas:
  - Integração com múltiplas plataformas de mídia.
  - Geração de transcrições locais, que podem ser indexadas e pesquisadas.
  - Arquitetura interessante para quem quer combinar download de mídia com indexação de texto.

### imsyy/yt-dlp-gui

- Projeto: `imsyy/yt-dlp-gui`.[^6]
- Descrição: GUI moderna multiplataforma para yt-dlp, com suporte a YouTube, Bilibili, TikTok e 1000+ sites.
- Características técnicas:
  - Construído com Tauri + Vue, combinando desempenho nativo com frontend moderno.
  - Permite configurar opções avançadas de yt-dlp através de uma interface amigável.
  - Serve como exemplo de integração entre ferramentas CLI e aplicações desktop modernas.

### jely2002/youtube-dl-gui (Open Video Downloader)

- Projeto: `jely2002/youtube-dl-gui` (Open Video Downloader).[^7]
- Descrição: GUI multiplataforma para youtube-dl/yt-dlp, feita em Rust com Tauri e Vue.
- Características técnicas:
  - Cross-platform (Windows, macOS, Linux).
  - Permite baixar vídeos, áudio, legendas e metadados de centenas de sites.
  - Código em Rust/TypeScript, útil para quem quer ver exemplos de integração com ferramentas CLI em Rust.

## Ferramentas focadas em YouTube

Há projetos específicos para YouTube, normalmente com UX simplificada e foco em vídeos, playlists e canais.
Esses projetos são bons exemplos se o escopo desejado for principalmente YouTube.

### Tyrrrz/YoutubeDownloader

- Projeto: `Tyrrrz/YoutubeDownloader`.[^8]
- Descrição: aplicativo com GUI para baixar vídeos, playlists e canais do YouTube em vários formatos.
- Características técnicas:
  - Disponível como aplicação desktop, com interface simples e foco em YouTube.
  - Permite baixar múltiplos vídeos e playlists com poucos cliques.
  - Código útil como referência de implementação de UX específica para YouTube.

### shohan-001/youtube-downloader

- Projeto: `shohan-001/youtube-downloader`.[^9]
- Descrição: downloader em Python para YouTube, com suporte a vídeo (MP4) e áudio (MP3), playlists e uso em servidores (VPS), baseado em yt-dlp.
- Características técnicas:
  - Escrito em Python, fácil de ler e adaptar.
  - Já incorpora práticas de uso de yt-dlp via código, servindo como exemplo direto para integrações.

### Página de tópicos "youtube-downloader" no GitHub

- Página: `github.com/topics/youtube-downloader`.[^10]
- Descrição: lista de projetos rotulados com o tópico "youtube-downloader", incluindo bibliotecas, aplicações web, apps Android, GUIs e scripts diversos.
- Relevância:
  - Serve como ponto de partida para descobrir mais opções em diferentes linguagens (Python, JavaScript, C#, etc.).
  - Útil para encontrar projetos alinhados com stacks específicos.

## Repositórios específicos para Hotmart

Para Hotmart, existem projetos nichados, focados em cursos e players específicos.
Esses repositórios exemplificam estratégias para lidar com players nativos e fluxos de download de listas de vídeos.

### diegofcpereira/HotmartCourseDownloader

- Projeto: `diegofcpereira/HotmartCourseDownloader`.[^11]
- Descrição: extensão de Chrome para download com um clique de todos os vídeos de um curso Hotmart, desde que o curso use um dos players nativos da plataforma.
- Características técnicas:
  - Baseado em Chrome extension, interage com a página do curso.
  - Script coleta URLs dos vídeos do player Hotmart.
  - Serve como exemplo de como extrair links de vídeo em contexto de plataformas de curso.

### maxleonca/hotmart-video-download

- Projeto: `maxleonca/hotmart-video-download`.[^12]
- Descrição: script para baixar vídeos de cursos Hotmart; fluxo sugerido é usar uma extensão (como IDM) para pegar o link `.m3u8` do vídeo, colar no programa e depois converter o `.m3u8` com VLC.
- Características técnicas:
  - Código orientado a manipular URLs `.m3u8` gerados pelo player.
  - Integração com ferramentas externas (IDM e VLC) para completar o fluxo de download e conversão.
  - Demonstra abordagem prática para lidar com streams segmentados.

## Como integrar essas ferramentas em fluxos de desenvolvimento

Do ponto de vista de desenvolvimento (web games, dashboards, automações), a abordagem mais comum é usar uma ferramenta CLI robusta (como yt-dlp) como backend e construir interfaces, APIs ou bots em cima dela.[^1]

Algumas estratégias práticas:

- **Scripts Python**:
  - Importar yt-dlp como módulo e chamar as funções de download diretamente.
  - Usar subprocess para executar yt-dlp/youtube-dl e capturar saída.
  - Integrar com filas de tarefas (Celery/RQ) para processar downloads em background.

- **Aplicações Node/JavaScript**:
  - Usar child_process para chamar yt-dlp/youtube-dl a partir de servidores Node.
  - Integrar com Electron ou Tauri para criar GUIs desktop que encapsulam chamadas CLI.

- **Web dashboards e jogos**:
  - Manter o download no backend, expondo apenas APIs para solicitar tarefas de download.
  - Evitar rodar download diretamente no browser, já que isso depende das políticas de CORS e da origem dos vídeos.
  - Combinar download de mídia com geração de transcrições ou metadados, pensando em aplicações com IA (indexação, busca semântica, etc.).[^5]

## Considerações legais e de termos de uso

O uso de ferramentas de download de vídeo precisa respeitar direitos autorais e termos de uso das plataformas.
YouTube, Hotmart e outros sites possuem políticas específicas que podem proibir o download não autorizado de conteúdo, especialmente quando se trata de cursos pagos ou materiais protegidos.

Boas práticas:

- Utilizar essas ferramentas apenas para conteúdos próprios ou licenciados.
- Verificar sempre os termos de uso da plataforma antes de automatizar downloads.
- Em ambientes de produção ou produtos comerciais, considerar orientação jurídica para evitar violação de direitos.

## Conclusão

Há um ecossistema maduro de ferramentas open source para download de vídeos de YouTube, Hotmart e muitos outros sites, com destaque para yt-dlp e youtube-dl como base técnica.[^2][^1]
Projetos com GUI, como Arroxy, ytDownloader, VidBee, yt-dlp-gui e Open Video Downloader, demonstram diferentes abordagens de integração entre ferramentas CLI e interfaces modernas.[^3][^4][^7][^6][^5]
Para Hotmart, repositórios nichados como HotmartCourseDownloader e hotmart-video-download ilustram estratégias específicas para lidar com players e streams.
Esses projetos servem tanto como ferramentas prontas para uso quanto como referências práticas de arquitetura e implementação para desenvolvedores interessados em automação, jogos web e aplicações que manipulam mídia.

---

## References

1. [yt-dlp/yt-dlp: A feature-rich command-line audio/video downloader](https://github.com/yt-dlp/yt-dlp) - A feature-rich command-line audio/video downloader - yt-dlp/yt-dlp

2. [GitHub - ytdl-org/youtube-dl: Command-line program to download ...](https://github.com/ytdl-org/youtube-dl) - Command-line program to download videos from YouTube.com and other video sites - ytdl-org/youtube-dl

3. [aandrew-me/ytDownloader: Desktop app to download ...](https://github.com/aandrew-me/ytdownloader) - Desktop app to download audio/video from hundreds of sites - aandrew-me/ytDownloader

4. [GitHub - antonio-orionus/Arroxy: Free open-source YouTube and + ...](https://github.com/antonio-orionus/Arroxy) - Free open-source YouTube and +2000 sites downloader GUI based on yt-dlp for Windows, macOS, and Linu...

5. [GitHub - nexmoe/VidBee: Download video and audio from YouTube ...](https://github.com/nexmoe/VidBee) - Download video and audio from YouTube , TikTok , Twitter , Instagram , Facebook , Twitch , Bilibili ...

6. [GitHub - imsyy/yt-dlp-gui: A modern cross-platform GUI for yt ...](https://github.com/imsyy/yt-dlp-gui) - A modern cross-platform GUI for yt-dlp. Download videos from YouTube, Bilibili, TikTok and 1000+ sit...

7. [jely2002/youtube-dl-gui: Open Video Downloader - GitHub](https://github.com/jely2002/youtube-dl-gui) - Open Video Downloader - A cross-platform GUI for youtube-dl made in Rust with Tauri and Vue + Typesc...

8. [Tyrrrz/YoutubeDownloader: Downloads videos and ... - GitHub](https://github.com/Tyrrrz/YoutubeDownloader) - Downloads videos and playlists from YouTube. Contribute to Tyrrrz/YoutubeDownloader development by c...

9. [shohan-001/youtube-downloader: YouTube Video & Audio ...](https://github.com/shohan-001/youtube-downloader) - YouTube Video & Audio Downloader - Download videos (MP4) or extract audio (MP3) with quality options...

10. [youtube-downloader · GitHub Topics](https://github.com/topics/youtube-downloader) - GitHub is where people build software. More than 150 million people use GitHub to discover, fork, an...

11. [A Chrome extension to single-click download all videos ...](https://github.com/diegofcpereira/HotmartCourseDownloader) - A Chrome extension to single-click download all videos from a Hotmart course. · It works only if the...

12. [maxleonca/hotmart-video-download: A script for ...](https://github.com/maxleonca/hotmart-video-download) - 1: USE IDM BROWSER EXTENSION (INTERNET DOWNLOAD MANAGER) TO GET THE VIDEO LINK · 2: PASTE THE LINK I...


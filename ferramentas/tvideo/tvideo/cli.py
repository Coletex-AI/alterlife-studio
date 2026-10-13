import sys
import logging
from pathlib import Path
import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table

from tvideo.config import config
from tvideo.core.pipeline import TVideoPipeline
from tvideo.output.formatter import list_formats

console = Console()

def setup_logging(verbose: bool):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format='%(levelname)s - %(message)s')

@click.group()
@click.option('--verbose', is_flag=True, help='Ativar logs detalhados (debug).')
def cli(verbose):
    """TVideo: Ferramenta de processamento e análise de vídeos com IA."""
    setup_logging(verbose)
    config.ensure_dirs()

@cli.command()
@click.argument('url')
@click.option('--format', '-f', 'format_type', default='summary', help='Formato de saída desejado.')
@click.option('--output', '-o', help='Caminho do arquivo de saída personalizado.')
@click.option('--language', '-l', help='Idioma para a saída (ex: pt-BR, en-US).')
@click.option('--force', is_flag=True, help='Forçar reprocessamento mesmo se já existir.')
def process(url, format_type, output, language, force):
    """Processa um vídeo, extrai transcrição e gera uma análise."""
    pipeline = TVideoPipeline()
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        transient=True,
    ) as progress:
        progress.add_task(description=f"Processando vídeo...", total=None)
        try:
            result = pipeline.process(url, format_type=format_type, language=language, force_reprocess=force)
            console.print(f"[bold green]✓ Vídeo processado com sucesso![/bold green]")
            console.print(f"Salvo em: {result.output_path}")
            
            # Show a snippet of the result
            md = Markdown(result.output)
            console.print(Panel(md, title="Resultado Gerado", border_style="green"))
            
        except Exception as e:
            console.print(f"[bold red]Erro ao processar:[/bold red] {str(e)}")
            sys.exit(1)

@cli.command()
@click.argument('url')
def chat(url):
    """Inicia um chat interativo com o conteúdo do vídeo."""
    pipeline = TVideoPipeline()
    console.print(f"[bold blue]TVideo Chat[/bold blue] - Digite 'sair' para encerrar.")
    
    while True:
        question = console.input("[bold green]Pergunta:[/bold green] ")
        if question.lower() in ['sair', 'exit', 'quit']:
            break
            
        if not question.strip():
            continue
            
        with console.status("[bold yellow]Analisando vídeo..."):
            try:
                response = pipeline.chat(url, question)
                console.print("\n[bold]Resposta:[/bold]")
                md = Markdown(response["answer"])
                console.print(Panel(md))
                
                if response["sources"]:
                    console.print("\n[bold]Fontes (Timestamps):[/bold]")
                    for source in response["sources"]:
                        console.print(f"• [link={source['link']}]{source['time']}[/link] - {source['text']}")
                console.print("\n")
            except Exception as e:
                console.print(f"[bold red]Erro:[/bold red] {str(e)}")

@cli.command()
@click.argument('url')
@click.option('--export-format', default='md', type=click.Choice(['srt', 'vtt', 'txt', 'md', 'json']), help='Formato de exportação.')
@click.option('--output', '-o', help='Caminho do arquivo de saída.')
def transcript(url, export_format, output):
    """Obtém a transcrição pura do vídeo no formato desejado."""
    pipeline = TVideoPipeline()
    with console.status(f"[bold yellow]Extraindo transcrição no formato {export_format}..."):
        try:
            path = pipeline.export(url, format_type=export_format, output_path=output)
            console.print(f"[bold green]✓ Transcrição exportada para: {path}[/bold green]")
        except Exception as e:
            console.print(f"[bold red]Erro:[/bold red] {str(e)}")

@cli.command()
@click.argument('file_or_urls', nargs=-1)
@click.option('--format', '-f', 'format_type', default='summary', help='Formato de saída desejado.')
def batch(file_or_urls, format_type):
    """Processa múltiplos vídeos (URLs ou arquivo com URLs)."""
    urls = []
    
    # Check if first arg is a file
    if len(file_or_urls) == 1 and Path(file_or_urls[0]).is_file():
        with open(file_or_urls[0], 'r') as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    else:
        urls = list(file_or_urls)
        
    if not urls:
        console.print("[yellow]Nenhuma URL fornecida.[/yellow]")
        return
        
    pipeline = TVideoPipeline()
    console.print(f"Processando {len(urls)} vídeos em lote...")
    
    results = pipeline.batch_process(urls, format_type=format_type)
    console.print(f"[bold green]Concluído: {len(results)}/{len(urls)} vídeos processados com sucesso.[/bold green]")

@cli.command()
def formats():
    """Lista todos os formatos de saída disponíveis para processamento."""
    formats_list = list_formats()
    
    table = Table(title="Formatos de Saída Disponíveis")
    table.add_column("Nome", style="cyan", no_wrap=True)
    table.add_column("Descrição", style="magenta")
    
    for fmt in formats_list:
        table.add_row(fmt['name'], fmt['description'])
        
    console.print(table)

@cli.command()
def check():
    """Verifica dependências do sistema."""
    console.print("[bold blue]Verificando dependências...[/bold blue]")
    
    # Minimal check example
    try:
        import yt_dlp
        console.print("[green]✓ yt-dlp instalado[/green]")
    except ImportError:
        console.print("[red]✗ yt-dlp ausente[/red]")
        
    # ffmpeg check
    import subprocess
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        console.print("[green]✓ ffmpeg encontrado[/green]")
    except (subprocess.CalledProcessError, FileNotFoundError):
        console.print("[red]✗ ffmpeg não encontrado no PATH[/red]")
        
    # ollama check
    try:
        # Pinging local ollama API could go here
        import requests
        res = requests.get('http://localhost:11434/api/version', timeout=2)
        if res.status_code == 200:
            console.print("[green]✓ Ollama em execução[/green]")
    except Exception:
        console.print("[yellow]! Ollama parece não estar em execução na porta padrão[/yellow]")

@cli.command(name='list')
@click.option('--platform', help='Filtrar por plataforma (ex: youtube).')
@click.option('--limit', default=50, help='Limite de resultados.')
def list_videos(platform, limit):
    """Lista todos os vídeos processados na biblioteca."""
    pipeline = TVideoPipeline()
    videos = pipeline.list_library(platform=platform, limit=limit)
    
    if not videos:
        console.print("[yellow]Nenhum vídeo encontrado na biblioteca.[/yellow]")
        return
        
    table = Table(title="Vídeos na Biblioteca")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Título", style="magenta")
    table.add_column("Plataforma", style="green")
    table.add_column("Data", style="blue")
    
    for v in videos:
        table.add_row(
            v.get('video_id', ''),
            v.get('title', 'Sem título')[:50] + '...' if len(v.get('title', '')) > 50 else v.get('title', 'Sem título'),
            v.get('platform', ''),
            v.get('processed_at', '')[:10]
        )
        
    console.print(table)

@cli.command()
@click.argument('video_id_or_url')
def info(video_id_or_url):
    """Mostra informações detalhadas sobre um vídeo."""
    from tvideo.core.downloader import extract_video_id
    try:
        video_id = extract_video_id(video_id_or_url)
    except Exception:
        video_id = video_id_or_url
        
    pipeline = TVideoPipeline()
    data = pipeline.get_video_info(video_id)
    
    if not data:
        console.print(f"[bold red]Vídeo {video_id} não encontrado na biblioteca.[/bold red]")
        return
        
    console.print(f"[bold blue]Informações do Vídeo:[/bold blue] {video_id}")
    for k, v in data.items():
        if k == 'tags':
            console.print(f"  [bold]tags:[/bold] {', '.join(v) if v else 'Nenhuma'}")
        else:
            console.print(f"  [bold]{k}:[/bold] {v}")

@cli.command()
@click.argument('query')
def search(query):
    """Busca vídeos na biblioteca por termo."""
    pipeline = TVideoPipeline()
    results = pipeline.search(query)
    
    lib_res = results.get('library', [])
    if not lib_res:
        console.print("[yellow]Nenhum resultado encontrado na biblioteca.[/yellow]")
        return
        
    table = Table(title=f"Resultados da Busca: '{query}'")
    table.add_column("ID", style="cyan")
    table.add_column("Título", style="magenta")
    
    for v in lib_res:
        table.add_row(v.get('video_id', ''), v.get('title', ''))
        
    console.print(table)

@cli.command()
@click.argument('video_id')
@click.argument('tags', nargs=-1)
def tag(video_id, tags):
    """Adiciona tags a um vídeo."""
    if not tags:
        console.print("[yellow]Nenhuma tag fornecida.[/yellow]")
        return
        
    pipeline = TVideoPipeline()
    pipeline.add_tags(video_id, list(tags))
    console.print(f"[green]Tags {tags} adicionadas ao vídeo {video_id}.[/green]")

@cli.command()
def stats():
    """Mostra estatísticas da biblioteca e vectorstore."""
    pipeline = TVideoPipeline()
    data = pipeline.get_stats()
    
    console.print("[bold blue]Estatísticas do TVideo[/bold blue]")
    console.print(f"Total de Vídeos: {data.get('total_videos', 0)}")
    console.print(f"Total de Chunks no Vectorstore: {data.get('vectorstore_count', 0)}")
    console.print(f"Último processamento: {data.get('last_processed', 'Nunca')}")
    
    if data.get('total_by_platform'):
        console.print("\n[bold]Por Plataforma:[/bold]")
        for p, count in data['total_by_platform'].items():
            console.print(f"  - {p}: {count}")

@cli.command()
@click.argument('video_id')
def delete(video_id):
    """Remove um vídeo da biblioteca e do vectorstore."""
    pipeline = TVideoPipeline()
    
    # Excluir da biblioteca
    deleted_lib = pipeline.library.delete_video(video_id)
    
    # Excluir do vectorstore
    try:
        pipeline.vectorstore.delete_video(video_id)
        deleted_vs = True
    except Exception:
        deleted_vs = False
        
    if deleted_lib or deleted_vs:
        console.print(f"[green]Vídeo {video_id} removido com sucesso.[/green]")
    else:
        console.print(f"[red]Vídeo {video_id} não encontrado.[/red]")

if __name__ == '__main__':
    cli()

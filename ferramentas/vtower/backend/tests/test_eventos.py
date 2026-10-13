import threading

from vtower.eventos import Broker, Evento


def test_inscrito_recebe_evento():
    b = Broker()
    with b.inscrever() as sub:
        b.publicar(Evento("job.progresso", {"id": 1}))
        e = sub.receber(timeout=1)
    assert e is not None
    assert e.tipo == "job.progresso"
    assert e.dados == {"id": 1}


def test_dois_inscritos_recebem_o_mesmo_evento():
    b = Broker()
    with b.inscrever() as a, b.inscrever() as c:
        b.publicar(Evento("x", {}))
        assert a.receber(timeout=1) is not None
        assert c.receber(timeout=1) is not None


def test_sem_inscritos_publicar_nao_levanta():
    Broker().publicar(Evento("x", {}))


def test_receber_sem_evento_devolve_none_no_timeout():
    b = Broker()
    with b.inscrever() as sub:
        assert sub.receber(timeout=0.01) is None


def test_sair_do_contexto_remove_a_inscricao():
    b = Broker()
    with b.inscrever():
        assert b.inscritos == 1
    assert b.inscritos == 0


def test_inscricao_e_removida_mesmo_com_excecao():
    b = Broker()
    try:
        with b.inscrever():
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert b.inscritos == 0


def test_fila_cheia_descarta_o_mais_antigo():
    """Navegador lento nao pode travar worker; o estado recente e o que vale."""
    b = Broker(tamanho_fila=3)
    with b.inscrever() as sub:
        for n in range(5):
            b.publicar(Evento("x", {"n": n}))

        recebidos = [sub.receber(timeout=0.01) for _ in range(3)]
        assert [e.dados["n"] for e in recebidos] == [2, 3, 4]
        assert sub.receber(timeout=0.01) is None
        assert sub.descartados == 2


def test_publicar_de_outra_thread_chega():
    b = Broker()
    with b.inscrever() as sub:
        threading.Thread(target=lambda: b.publicar(Evento("x", {"v": 7}))).start()
        e = sub.receber(timeout=2)
    assert e is not None
    assert e.dados["v"] == 7


def test_muitas_threads_publicando_nao_perdem_eventos():
    b = Broker(tamanho_fila=1000)
    with b.inscrever() as sub:
        threads = [
            threading.Thread(target=lambda i=i: b.publicar(Evento("x", {"i": i})))
            for i in range(50)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        vistos = []
        while (e := sub.receber(timeout=0.05)) is not None:
            vistos.append(e.dados["i"])

    assert sorted(vistos) == list(range(50))

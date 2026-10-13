// Voz do personagem (V05): escolher da biblioteca de vozes; a proposta do agente espera a pessoa aceitar ou recusar.
import { useId, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { CharacterVoice as CharacterVoiceView, Voice } from "../../api/vozes";
import { useToast } from "../../components/feedback";
import { Callout } from "../../components/ui";
import { NavLink, paths } from "../../navigation";

export function CharacterVoice({ name, current, voices, onChanged }: {
  name: string;
  current: CharacterVoiceView;
  voices: Voice[];
  onChanged: () => Promise<void>;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const selectorId = useId();

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError("");
    try {
      await action();
      notify(done);
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  const proposal = current.proposal;
  return (
    <div className="character-voice" data-testid={`character-voice-${name}`}>
      <label className="character-voice__row">
        <strong>Voz</strong>
        <select
          id={selectorId}
          aria-label={`Voz de ${name}`}
          disabled={busy || voices.length === 0}
          value={current.voice?.id ?? ""}
          onChange={(e) => void run(() => api.setCharacterVoice(current.entity_id, e.target.value || null), e.target.value ? "Voz escolhida." : "Voz retirada.")}
        >
          <option value="">{voices.length ? "Sem voz" : "Nenhuma voz na biblioteca"}</option>
          {voices.map((v) => (
            <option key={v.id} value={v.id}>
              {v.name} · {v.engine}
            </option>
          ))}
        </select>
        {voices.length === 0 && <NavLink to={paths.voices}>Abrir Vozes</NavLink>}
      </label>
      {error && <Callout tone="error" role="alert">{error} — <a href={`#${selectorId}`} onClick={e => { e.preventDefault(); document.getElementById(selectorId)?.focus(); }}>Conferir a voz escolhida acima</a> ou <NavLink to={paths.voices}>abrir a biblioteca de vozes</NavLink>.</Callout>}
      {current.voice && voices.find((v) => v.id === current.voice!.id)?.has_sample && (
        <audio controls preload="none" src={urls.voiceSample(current.voice.id)} aria-label={`Amostra da voz de ${name}`} />
      )}
      {proposal && (
        <div className="character-voice__row" data-testid="voice-proposal">
          <span>
            Proposta de {proposal.proposed_by}: <strong>{proposal.voice.name}</strong> — {proposal.reason}
          </span>
          {voices.find((v) => v.id === proposal.voice.id)?.has_sample && (
            <audio controls preload="none" src={urls.voiceSample(proposal.voice.id)} aria-label={`Amostra da voz proposta para ${name}`} />
          )}
          {/* Decidir só em Para aprovar (Coletex, 12/10): ouvir aqui, decidir lá. */}
          <NavLink className="btn btn--sm btn--primary" to={paths.inboxDecision("voz", proposal.id, paths.voices)}>Decidir em Para aprovar</NavLink>
        </div>
      )}
    </div>
  );
}

// The Context slot: the write-up of the case on screen (problem, variables, formalization, scope, variants, reading) with the
// dataset's citation read from the manifest. A case without a write-up declares itself unavailable and names the module.
import { PlotCard, useShellLang } from '@fasl-work/caos-app-shell';
import { writeupOf } from '../content/cases';
import { LoadFailure, Loading, Unavailable, useCase } from './case-state';

export function ContextView() {
  const c = useCase();
  const lang = useShellLang();
  let body;
  if (c.manifest.state !== 'ready') body = c.manifest.state === 'loading' ? <Loading /> : <LoadFailure state={c.manifest} />;
  else {
    const m = c.manifest.data;
    const w = writeupOf(c.caseId);
    body = w ? (
      <article className="wb-context" data-state="ready" data-case={c.caseId}>
        {w.sections.map((s) => (
          <section key={s.id} data-section={s.id}>
            <h3>{s.title[lang]}</h3>
            {s.body(m, lang)}
          </section>
        ))}
        <p className="wb-source" data-section="source">
          <span translate="no">{m.source.citation}</span>{' '}
          <a href={m.source.url} target="_blank" rel="noreferrer" translate="no">{m.source.url}</a>{' '}
          <span translate="no">{m.source.licence_id}</span>
        </p>
      </article>
    ) : (
      <Unavailable reason={{ en: `The write-up of the case ${c.caseId} is not written yet (it would be src/content/cases/${c.caseId}.tsx).`, es: `La descripción del caso ${c.caseId} aún no está escrita (sería src/content/cases/${c.caseId}.tsx).` }} />
    );
  }
  return (
    <PlotCard fill title={{ en: 'About this case', es: 'Sobre este caso' }} lane="replay" provenance="published">
      {body}
    </PlotCard>
  );
}


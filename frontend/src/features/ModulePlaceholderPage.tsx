interface ModulePlaceholderProps {
  title: string
  serviceName: string
  endpoint: string
  description: string
}

export function ModulePlaceholderPage({
  title,
  serviceName,
  endpoint,
  description,
}: ModulePlaceholderProps) {
  return (
    <section className="space-y-4">
      <div>
        <h2 className="text-2xl font-semibold text-white">{title}</h2>
        <p className="mt-1 text-sm text-slate-400">{description}</p>
      </div>
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-sm text-slate-300">
        <p>
          <span className="font-medium text-slate-100">Backing Service:</span>{' '}
          <code className="text-cyan-300">{serviceName}</code>
        </p>
        <p className="mt-1">
          <span className="font-medium text-slate-100">Gateway Prefix:</span>{' '}
          <code className="text-cyan-300">{endpoint}</code>
        </p>
      </div>
    </section>
  )
}

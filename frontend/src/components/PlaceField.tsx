import { useEffect, useId, useState, type KeyboardEvent } from 'react'
import { endpoint, popularPlaces, searchPlaces, type Endpoint, type MapPlace } from '../services/placeSearch.ts'
import { Icon } from './ui.tsx'

export function PlaceField({ label, placeholder, value, testId, disabled, remoteEnabled, onChange, onFocus }: {
  label: string; placeholder: string; value: Endpoint; testId: string; disabled: boolean
  remoteEnabled: boolean
  onChange: (value: Endpoint) => void
  onFocus?: () => void
}) {
  const id = useId()
  const [focused, setFocused] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [highlighted, setHighlighted] = useState(-1)
  const [remote, setRemote] = useState<{ query: string; places: MapPlace[]; error?: string }>()
  const query = value.text.trim()
  const searching = remoteEnabled && focused && expanded && query.length >= 2 && !value.place

  useEffect(() => {
    if (!searching) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      void searchPlaces(query, controller.signal).then(places => {
        if (!controller.signal.aborted) setRemote({ query, places })
      }).catch((error: unknown) => {
        if (!controller.signal.aborted) setRemote({ query, places: [], error: error instanceof Error ? error.message : '地点搜索暂不可用。' })
      })
    }, 320)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [query, searching])

  const locals = popularPlaces.filter(place => !query || place.name.includes(query) || `${place.name}市` === query).slice(0, 6)
  const result = remote?.query === query ? remote : null
  const options = [...locals, ...(result?.places ?? []).filter(place => !locals.some(local =>
    place.kind === 'area' && local.name === place.name.replace(/市$/, '')))]
  const open = focused && expanded && !disabled

  function choose(place: MapPlace) {
    onChange({ text: place.name, place })
    setExpanded(false)
    setHighlighted(-1)
  }

  function keyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return
    if (event.key === 'Escape' && open) {
      event.preventDefault()
      setExpanded(false)
    }
    if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && options.length) {
      event.preventDefault()
      setExpanded(true)
      const step = event.key === 'ArrowDown' ? 1 : -1
      setHighlighted(index => index < 0 ? (step === 1 ? 0 : options.length - 1) : (index + step + options.length) % options.length)
    }
    const option = options[highlighted]
    if (event.key === 'Enter' && open && option) {
      event.preventDefault()
      choose(option)
    }
  }

  return <div className="field place-field">
    <label htmlFor={id}>{label}</label>
    <div className="place-input">
      <Icon name="pin" size={17} />
      <input id={id} data-testid={testId} role="combobox" aria-autocomplete="list" aria-expanded={open}
        aria-controls={`${id}-choices`} aria-activedescendant={open && options[highlighted] ? `${id}-option-${highlighted}` : undefined}
        value={value.text} required maxLength={100} autoComplete="off" placeholder={placeholder} disabled={disabled}
        onFocus={() => { onFocus?.(); setFocused(true); setExpanded(!value.place) }} onBlur={() => { setFocused(false); setHighlighted(-1) }}
        onKeyDown={keyDown} onChange={event => {
          const next = endpoint(event.target.value)
          onChange(next)
          setExpanded(!next.place)
          setHighlighted(-1)
        }} />
    </div>
    <div className="place-popup" hidden={!open}>
      <ul role="listbox" id={`${id}-choices`} aria-label={`${label}搜索结果`}>
        {options.map((place, index) => <li key={`${place.name}:${place.location.longitude}:${place.location.latitude}`}
          id={`${id}-option-${index}`} role="option" aria-selected={index === highlighted}
          onMouseDown={event => event.preventDefault()} onClick={() => choose(place)}>
          <span>{place.name}</span>{(place.address || place.district) && <small>{place.address || place.district}</small>}
        </li>)}
      </ul>
      <div role="status" className="place-search-status">
        {searching && !result ? '正在查找地点…' : result?.error ?? (!options.length && (query.length < 2 ? '请输入至少两个字。' : '未找到结果，试试更完整的名称。'))}
      </div>
    </div>
  </div>
}

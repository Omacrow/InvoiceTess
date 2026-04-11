export const T = {
  surface: '#E7E5E4',
  primary: '#006666',
  text:    '#1E2938',
  success: '#00A63D',
  warning: '#FE9900',
  danger:  '#FF2157',
}

export const S = {
  raised:  '6px 6px 12px #c8c6c4, -6px -6px 12px #ffffff',
  pressed: 'inset 3px 3px 6px #c8c6c4, inset -3px -3px 6px #ffffff',
  subtle:  '3px 3px 6px #c8c6c4, -3px -3px 6px #ffffff',
  focus:   '0 0 0 2px #006666',
}

/** Typography helpers (use as spread: style={{ ...typ.label, color: T.primary }}) */
export const typ = {
  label: {
    fontSize: 10,
    fontWeight: 700,
    letterSpacing: '0.08em',
    textTransform: 'uppercase',
    color: T.text,
    opacity: 0.6,
  },
  body: {
    fontSize: 13,
    fontWeight: 400,
    color: T.text,
  },
  value: {
    fontSize: 22,
    fontWeight: 700,
    color: T.primary,
  },
  btn: {
    fontSize: 12,
    fontWeight: 600,
    letterSpacing: '0.03em',
    color: T.primary,
  },
  nav: {
    fontSize: 12,
    fontWeight: 700,
    letterSpacing: '0.05em',
  },
}

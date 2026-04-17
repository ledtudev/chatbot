type PoweredByBrandProps = {
  webappBrandRemoved?: boolean
  workspaceLogo?: string
  webappLogo?: string
  imgKey: number
}

const PoweredByBrand = ({
  webappBrandRemoved,
  workspaceLogo,
  webappLogo,
  imgKey,
}: PoweredByBrandProps) => {
  if (webappBrandRemoved)
    return null

  const previewLogo = workspaceLogo || (webappLogo ? `${webappLogo}?hash=${imgKey}` : '')

  return (
    <>
      <div className="system-2xs-medium-uppercase text-text-tertiary">POWERED BY</div>
      {previewLogo
        ? <img src={previewLogo} alt="logo" className="block h-5 w-auto" />
        : <span className="system-xs-semibold text-text-secondary">MDO AI</span>}
    </>
  )
}

export default PoweredByBrand

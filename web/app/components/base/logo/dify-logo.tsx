'use client'
import type { FC } from 'react'
import { cn } from '@langgenius/dify-ui/cn'
import { basePath } from '@/utils/var'

export type LogoStyle = 'default' | 'monochromeWhite'
export type LogoSize = 'large' | 'medium' | 'small'

export const logoSizeMap: Record<LogoSize, string> = {
  large: 'h-8',
  medium: 'h-6',
  small: 'h-4',
}

const logoTextSizeMap: Record<LogoSize, string> = {
  large: 'text-2xl',
  medium: 'text-lg',
  small: 'text-sm',
}

type DifyLogoProps = {
  style?: LogoStyle
  size?: LogoSize
  className?: string
}

const DifyLogo: FC<DifyLogoProps> = ({
  style = 'default',
  size = 'medium',
  className,
}) => {
  const isWhite = style === 'monochromeWhite'

  return (
    <div className={cn('flex items-center gap-1.5', className)}>
      <img
        src={`${basePath}/logo.png`}
        className={cn('block object-contain w-auto', logoSizeMap[size])}
        alt="MDO logo"
      />
      <span
        className={cn(
          'font-bold tracking-wide select-none',
          logoTextSizeMap[size],
          isWhite ? 'text-white' : 'text-[#1a1f36]',
        )}
      >
        MDO
      </span>
    </div>
  )
}

export default DifyLogo

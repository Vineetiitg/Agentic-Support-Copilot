import { forwardRef, type ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'ghost' | 'outline' | 'destructive'
  size?: 'default' | 'sm' | 'lg' | 'icon'
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(
          'inline-flex items-center justify-center rounded-lg font-medium transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-yellow-400/40 disabled:opacity-50 disabled:pointer-events-none',
          {
            'bg-yellow-400 hover:bg-yellow-300 text-zinc-950 font-semibold shadow-sm': variant === 'default',
            'hover:bg-zinc-900 text-zinc-300': variant === 'ghost',
            'border border-zinc-800 bg-zinc-950/60 hover:bg-zinc-900 hover:border-yellow-400/40 text-zinc-200': variant === 'outline',
            'bg-red-600/80 hover:bg-red-600 text-white': variant === 'destructive',
          },
          {
            'h-10 px-4 text-sm': size === 'default',
            'h-8 px-3 text-xs': size === 'sm',
            'h-12 px-6 text-base': size === 'lg',
            'h-9 w-9 p-0': size === 'icon',
          },
          className
        )}
        {...props}
      />
    )
  }
)
Button.displayName = 'Button'
export { Button }

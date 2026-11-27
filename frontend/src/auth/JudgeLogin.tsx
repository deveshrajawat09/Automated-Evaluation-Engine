import { PortalLogin, type PortalLoginProps } from './PortalLogin'

type Props = Omit<PortalLoginProps, 'role'>

export const JudgeLogin = (props: Props) => <PortalLogin {...props} role="JUDGE" />

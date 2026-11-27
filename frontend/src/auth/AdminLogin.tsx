import { PortalLogin, type PortalLoginProps } from './PortalLogin'

type Props = Omit<PortalLoginProps, 'role'>

export const AdminLogin = (props: Props) => <PortalLogin {...props} role="ADMIN" />

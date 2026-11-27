import { PortalLogin, type PortalLoginProps } from './PortalLogin'

type Props = Omit<PortalLoginProps, 'role'>

export const HostAdminLogin = (props: Props) => <PortalLogin {...props} role="ORGANIZER" />

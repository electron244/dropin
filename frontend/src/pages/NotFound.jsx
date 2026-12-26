import { Button, Empty, Page } from '../components/ui';
import { useTitle } from '../hooks/useApi';

export default function NotFound() {
  useTitle('Page not found');
  return <Page title="Nothing plays here"><Empty title="This page does not exist" action={<Button kind="sound" to="/">Go home</Button>}>The link may be old or mistyped.</Empty></Page>;
}

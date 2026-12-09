import { useEffect } from "react";
import { NativeStackScreenProps } from "@react-navigation/native-stack";
import { portalBySlug } from "../../auth/portals";
import { AuthStackParamList } from "../../navigation/types";
import LoginScreen from "./LoginScreen";

type Props = NativeStackScreenProps<AuthStackParamList, "Login">;

export default function LoginScreenRoute({ route, navigation }: Props) {
  const portal = portalBySlug(route.params.portalSlug);

  useEffect(() => {
    if (!portal) navigation.replace("PortalSelect");
  }, [portal, navigation]);

  if (!portal) return null;
  return <LoginScreen portal={portal} />;
}

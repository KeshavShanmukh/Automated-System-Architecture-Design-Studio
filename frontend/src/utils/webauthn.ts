function base64urlToBuffer(base64url: string): ArrayBuffer {
  const padding = '='.repeat((4 - (base64url.length % 4)) % 4);
  const base64 = (base64url + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = atob(base64);
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) {
    bytes[i] = raw.charCodeAt(i);
  }
  return bytes.buffer;
}

function bufferToBase64url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let str = '';
  for (let i = 0; i < bytes.byteLength; i++) {
    str += String.fromCharCode(bytes[i]);
  }
  return btoa(str).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export async function runPasskeyRegistrationCeremony(options: Record<string, unknown>): Promise<Record<string, unknown>> {
  const publicKey = { ...options } as unknown as PublicKeyCredentialCreationOptions & {
    challenge: string | ArrayBuffer;
    user: { id: string | ArrayBuffer; name: string; displayName: string };
    excludeCredentials?: Array<{ id: string | ArrayBuffer; type: PublicKeyCredentialType }>;
  };

  publicKey.challenge = base64urlToBuffer(publicKey.challenge as unknown as string);
  publicKey.user = {
    ...publicKey.user,
    id: base64urlToBuffer(publicKey.user.id as unknown as string),
  };
  if (publicKey.excludeCredentials) {
    publicKey.excludeCredentials = publicKey.excludeCredentials.map((c) => ({
      ...c,
      id: base64urlToBuffer(c.id as unknown as string),
    }));
  }

  const cred = (await navigator.credentials.create({
    publicKey: publicKey as PublicKeyCredentialCreationOptions,
  })) as PublicKeyCredential | null;
  if (!cred) {
    throw new Error('Passkey creation was cancelled.');
  }
  const resp = cred.response as AuthenticatorAttestationResponse;
  return {
    id: cred.id,
    rawId: bufferToBase64url(cred.rawId),
    type: cred.type,
    response: {
      clientDataJSON: bufferToBase64url(resp.clientDataJSON),
      attestationObject: bufferToBase64url(resp.attestationObject),
      transports: typeof resp.getTransports === 'function' ? resp.getTransports() : [],
    },
  };
}

export async function runPasskeyAuthenticationCeremony(options: Record<string, unknown>): Promise<Record<string, unknown>> {
  const publicKey = { ...options } as unknown as PublicKeyCredentialRequestOptions & {
    challenge: string | ArrayBuffer;
    allowCredentials?: Array<{ id: string | ArrayBuffer; type: PublicKeyCredentialType }>;
  };

  publicKey.challenge = base64urlToBuffer(publicKey.challenge as unknown as string);
  if (publicKey.allowCredentials) {
    publicKey.allowCredentials = publicKey.allowCredentials.map((c) => ({
      ...c,
      id: base64urlToBuffer(c.id as unknown as string),
    }));
  }

  const cred = (await navigator.credentials.get({
    publicKey: publicKey as PublicKeyCredentialRequestOptions,
  })) as PublicKeyCredential | null;
  if (!cred) {
    throw new Error('Passkey sign-in was cancelled.');
  }
  const resp = cred.response as AuthenticatorAssertionResponse;
  return {
    id: cred.id,
    rawId: bufferToBase64url(cred.rawId),
    type: cred.type,
    response: {
      clientDataJSON: bufferToBase64url(resp.clientDataJSON),
      authenticatorData: bufferToBase64url(resp.authenticatorData),
      signature: bufferToBase64url(resp.signature),
      userHandle: resp.userHandle ? bufferToBase64url(resp.userHandle) : null,
    },
  };
}

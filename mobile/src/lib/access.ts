// What the plans open, in one place. The server decides and refuses on its own; this only keeps the app from offering what
// would be refused. With points off the wardrobe, its outfits and the model are Plus only, as before.
import { useStore } from './store';
import type { Tier } from './types';

export const wardrobeOpen = ({ tier, pointsOn }: { tier: Tier; pointsOn: boolean }) => pointsOn || tier === 'plus';
/** A new wardrobe photo is cleaned by itself (studio photo, or its background removed). */
export const cleansPhotos = ({ tier, pointsOn }: { tier: Tier; pointsOn: boolean }) => (pointsOn ? tier !== 'free' : tier === 'plus');
/** No images of its own in the plan: each one is a point, and the button says so. */
export const paysByPoint = ({ tier, pointsOn }: { tier: Tier; pointsOn: boolean }) => pointsOn && tier === 'free';

export const useWardrobeOpen = () => useStore(wardrobeOpen);
export const useCleansPhotos = () => useStore(cleansPhotos);
export const usePaysByPoint = () => useStore(paysByPoint);

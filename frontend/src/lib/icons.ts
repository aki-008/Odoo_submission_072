// Emoji -> Lucide icon map (single source of truth for UI iconography).
import {
  Bot, BookOpen, Brain, CalendarDays, Camera, CircleCheck, CircleDot, ClipboardList, Clock,
  CloudRain, Compass, Crown, Ear, FolderOpen, Footprints, Fuel, Globe, HardHat, Heart,
  IndianRupee, Inbox, KeyRound, Leaf, Lock, LockKeyhole, Mail, MapPin, Menu, MessageCircle,
  LogOut, Mic, Package, PartyPopper, Phone, PhoneCall, Play, Plus, ReceiptText, Ruler, Scale, ShieldCheck,
  Siren, Smartphone, Sprout, Tractor, TrendingDown, TrendingUp, TriangleAlert, Users, Volume2,
  Wheat, Wrench, X, Hammer, HandHeart,
} from 'lucide-svelte';
// lucide-svelte components don't match Svelte 5's generic Component<> signature — keep the map loose.
const MAP: Record<string, any> = {
  '🕒': Clock, '💰': IndianRupee, '🚜': Tractor, '⚠': TriangleAlert, '⚠️': TriangleAlert,
  '📞': Phone, '📖': BookOpen, '📐': Ruler, '📕': BookOpen, '📉': TrendingDown, '📈': TrendingUp,
  '🧭': Compass, '👥': Users, '👑': Crown, '🗂️': FolderOpen, '👨‍🌾': Sprout, '🌾': Wheat,
  '💚': Heart, '🌱': Sprout, '⚖️': Scale, '🧾': ReceiptText, '📍': MapPin, '📩': Mail,
  '🤖': Bot, '🔧': Wrench, '🛠': Hammer, '🍃': Leaf, '🚨': Siren, '🔐': LockKeyhole,
  '✅': CircleCheck, '📋': ClipboardList, '🔑': KeyRound, '🙏': HandHeart, '🎙️': Mic,
  '🔊': Volume2, '🌐': Globe, '🛡️': ShieldCheck, '🤔': Brain, '👂': Ear, '🎤': Mic,
  '🗓️': CalendarDays, '➕': Plus, '🔒': Lock, '☎️': PhoneCall, '💬': MessageCircle,
  '🚶': Footprints, '📱': Smartphone, '📥': Inbox, '🎉': PartyPopper, '🌧️': CloudRain,
  '📦': Package, '👷': HardHat, '✕': X, '☰': Menu, '▶': Play, '🚪': LogOut,
  '⛽': Fuel, '🔴': CircleDot, '📷': Camera,
};

export function iconFor(symbol: string): any {
  return MAP[symbol] ?? MAP[symbol.replace(/\uFE0F/g, '')];
}

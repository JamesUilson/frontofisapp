/**
 * «Yoshlar Front Ofisi» taqdimoti slaydlari.
 * Asl PPTX («Front ofis taqdimot zoom uchun») mazmuni asosida qayta dizayn qilingan.
 * Har bir slayd 1600 × 900 o'lchamli sahnaga chiziladi.
 */
import {
  BarChart3,
  Building2,
  CalendarCheck,
  Clapperboard,
  Eraser,
  FileBarChart,
  Globe,
  GraduationCap,
  HeartPulse,
  Instagram,
  Landmark,
  Map as MapIcon,
  MapPin,
  Megaphone,
  Mic,
  Phone,
  PlayCircle,
  QrCode,
  Radar,
  Send,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Trophy,
  UserPlus,
  Users,
} from "lucide-react";
import QRCode from "qrcode";
import { useEffect, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

import { A, Count, Img, Kicker } from "./primitives";

export interface SlideDef {
  id: string;
  title: string;
  /** Umumiy ko'rinish uchun kichik rasm */
  thumb: string;
  dark: boolean;
  /** Slayddagi rasmlar — oldindan yuklash uchun */
  assets: string[];
  render: () => ReactNode;
}

/* ------------------------------------------------------------ umumiy */

function Title({ children, dark = false, d = 120, className }: { children: ReactNode; dark?: boolean; d?: number; className?: string }) {
  return (
    <A
      v="up"
      d={d}
      as="h2"
      className={cn(
        "font-display text-[68px] font-extrabold leading-[1.02] tracking-[-0.02em]",
        dark ? "text-white" : "text-[#0b1a3f]",
        className,
      )}
    >
      {children}
    </A>
  );
}

function Grad({ children, from = "#7cc0ff", to = "#22b35b" }: { children: ReactNode; from?: string; to?: string }) {
  return (
    // inline-block va -webkit-text-fill-color — Safari'da gradient matn yo'qolib qolmasligi uchun
    <span
      className="inline-block bg-clip-text pb-[0.06em] text-transparent [-webkit-text-fill-color:transparent]"
      style={{ backgroundImage: `linear-gradient(100deg, ${from}, ${to})`, WebkitBackgroundClip: "text" }}
    >
      {children}
    </span>
  );
}

function IconBubble({ icon: Icon, color = "#2f86eb", size = 64, dark = false }: { icon: typeof Users; color?: string; size?: number; dark?: boolean }) {
  return (
    <span
      className="flex shrink-0 items-center justify-center rounded-2xl"
      style={{
        width: size,
        height: size,
        background: dark ? `${color}2e` : `${color}17`,
        color,
        boxShadow: dark ? `inset 0 0 0 1px ${color}55` : undefined,
      }}
    >
      <Icon style={{ width: size * 0.5, height: size * 0.5 }} strokeWidth={2} aria-hidden />
    </span>
  );
}

function Footer({ n, dark }: { n: number; dark: boolean }) {
  return (
    <div
      className={cn(
        "absolute bottom-8 left-[96px] right-[96px] flex items-center justify-between text-[15px] font-semibold tracking-wide",
        dark ? "text-white/40" : "text-[#0b1a3f]/35",
      )}
    >
      <span>YOSHLAR FRONT OFISI · 2026</span>
      <span className="tabular-nums">{String(n).padStart(2, "0")}</span>
    </div>
  );
}

/* --------------------------------------------------------- 1. muqova */

function Cover() {
  return (
    <div className="pz-dark absolute inset-0">
      <div className="absolute inset-0 overflow-hidden">
        <Img src="c81-2.webp" className="pz-kb h-full w-full object-cover opacity-25" />
      </div>
      <div className="absolute inset-0 bg-gradient-to-r from-[#071233] via-[#071233]/90 to-[#071233]/70" />
      <div className="pz-grid-bg absolute inset-0 opacity-50" />

      <div className="absolute left-[110px] top-[120px] w-[860px]">
        <A v="down" d={100} className="flex items-center gap-4">
          <span className="flex h-[72px] w-[72px] items-center justify-center rounded-2xl bg-white p-1.5">
            <Img src="logo.webp" className="h-full w-full object-contain" />
          </span>
          <span className="text-[20px] font-bold uppercase tracking-[0.3em] text-white/70">Yoshlar ishlari agentligi</span>
        </A>

        <A v="blur" d={250} as="h1" className="mt-14 font-display text-[136px] font-extrabold leading-[0.92] tracking-[-0.035em]">
          Yoshlar
          <br />
          <Grad>Front Ofisi</Grad>
        </A>

        <A v="up" d={550} as="p" className="mt-8 max-w-[720px] text-[36px] font-medium leading-snug text-white/80">
          Giyohvandlikka qarshi yoshlar harakati
        </A>

        <A v="up" d={750} className="mt-12 flex items-center gap-4">
          <span className="rounded-full bg-white px-6 py-3 text-[22px] font-bold text-[#0b1a3f]">Fevral 2026</span>
          <span className="rounded-full border border-white/25 px-6 py-3 text-[22px] font-bold text-[#7cc0ff]">#StopNarko</span>
        </A>
      </div>

      <A v="zoom" d={350} className="absolute right-[110px] top-[150px] h-[600px] w-[600px]">
        <div className="pz-spin absolute inset-0 rounded-full border-2 border-dashed border-white/20" />
        <div className="absolute inset-[34px] rounded-full bg-gradient-to-br from-white to-[#dbe9ff] shadow-[0_30px_90px_rgba(0,0,0,0.45)]" />
        <div className="pz-float absolute inset-[70px]">
          <Img src="kids.webp" className="h-full w-full object-contain" />
        </div>
      </A>

      <A v="fade" d={1000} className="absolute bottom-10 left-[110px] right-[110px] flex items-center justify-between text-[18px] font-semibold text-white/45">
        <span>frontofis.uz</span>
        <span>@YoshlarFrontOfisi</span>
      </A>
    </div>
  );
}

/* ------------------------------------------- 2. kutilayotgan natijalar */

function Expected() {
  const cards = [
    { value: 10, suffix: "+", label: "ko'ngilli volontyor", text: "har bir tumanda giyohvandlikka qarshi jamoa", color: "#2f86eb", icon: Users },
    { value: 200, suffix: "+", label: "yosh qamrab olinadi", text: "har bir viloyatda harakat qamrovi", color: "#22b35b", icon: MapIcon },
  ];
  return (
    <div className="pz-light absolute inset-0">
      <div className="pz-grid-bg-light absolute inset-0 opacity-70" />
      <div className="absolute left-[96px] top-[96px] w-[820px]">
        <Kicker>Maqsad</Kicker>
        <Title className="mt-6">Kutilayotgan natijalar</Title>
        <A v="up" d={260} as="p" className="mt-7 text-[25px] leading-[1.55] text-[#3b4a6b]">
          Har bir tumanda giyohvandlik va giyohvand moddalar savdosiga qarshi kurashuvchi ko'ngilli volontyorlar jamoalari
          shakllanadi. Harakat yoshlar orasida sog'lom turmush tarzini targ'ib qiluvchi <b className="text-[#0b1a3f]">milliy yoshlar harakatiga</b> aylanadi.
        </A>

        <div className="mt-12 grid grid-cols-3 gap-6">
          {cards.map((card, index) => (
            <A key={card.label} v="up" d={480 + index * 140} className="rounded-3xl bg-white p-7 shadow-[0_18px_50px_rgba(15,36,99,0.10)]">
              <IconBubble icon={card.icon} color={card.color} size={56} />
              <p className="mt-5 font-display text-[64px] font-extrabold leading-none" style={{ color: card.color }}>
                <Count to={card.value} suffix={card.suffix} d={600 + index * 140} duration={1400} />
              </p>
              <p className="mt-2 text-[20px] font-bold text-[#0b1a3f]">{card.label}</p>
              <p className="mt-1 text-[17px] leading-snug text-[#5b6b85]">{card.text}</p>
            </A>
          ))}
          <A v="up" d={760} className="rounded-3xl bg-gradient-to-br from-[#0f2463] to-[#2f86eb] p-7 text-white shadow-[0_18px_50px_rgba(15,36,99,0.25)]">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white/15">
              <HeartPulse className="h-7 w-7" aria-hidden />
            </span>
            <p className="mt-5 font-display text-[34px] font-extrabold leading-[1.05]">Milliy harakat</p>
            <p className="mt-3 text-[17px] leading-snug text-white/80">sog'lom turmush tarzini targ'ib qiluvchi yoshlar tarmog'i</p>
          </A>
        </div>
      </div>

      <A v="right" d={300} className="absolute right-[70px] top-[150px] h-[600px] w-[560px]">
        <div className="absolute inset-x-[30px] bottom-[20px] top-[60px] rounded-[48px] bg-gradient-to-br from-[#e3efff] to-[#f2fbf5]" />
        <div className="pz-float-slow absolute inset-0">
          <Img src="ideas.webp" className="h-full w-full object-contain" />
        </div>
      </A>
      <Footer n={2} dark={false} />
    </div>
  );
}

/* --------------------------------------------- 3. amaldagi natijalar */

function Current() {
  const items = [
    { icon: MapIcon, title: "Barcha 14 hududda faoliyat", text: "Viloyatlar, Qoraqalpog'iston va Toshkent shahrida", color: "#7cc0ff" },
    { icon: GraduationCap, title: "Koordinatorlar uchun maxsus o'quv", text: "Profilaktika va targ'ibot bo'yicha tayyorgarlik", color: "#22b35b" },
    { icon: UserPlus, title: "Qo'shimcha a'zolar qabuli", text: "Jamoalar yangi ko'ngillilar bilan kengaymoqda", color: "#d9b56a" },
  ];
  return (
    <div className="pz-dark absolute inset-0">
      <div className="pz-grid-bg absolute inset-0 opacity-50" />
      <div className="absolute left-[96px] top-[96px]">
        <Kicker dark>Bugungi holat</Kicker>
        <Title dark className="mt-6">
          Amaldagi natijalar
        </Title>
      </div>

      <div className="absolute left-[96px] top-[360px] w-[700px]">
        <A v="blur" d={300} className="font-display text-[190px] font-extrabold leading-[0.9] tracking-[-0.04em]">
          <Grad>
            <Count to={28000} d={400} duration={2200} />+
          </Grad>
        </A>
        <A v="up" d={500} as="p" className="mt-5 text-[34px] font-semibold text-white/85">
          yosh ro'yxatdan o'tdi
        </A>
        <A v="line" d={700} className="mt-10 h-[6px] w-[520px] rounded-full bg-gradient-to-r from-[#7cc0ff] via-[#22b35b] to-transparent" />
      </div>

      <div className="absolute right-[96px] top-[150px] w-[600px] space-y-5">
        <A v="zoom" d={250} className="mx-auto mb-4 flex h-[230px] w-[230px] items-center justify-center rounded-full bg-white shadow-[0_20px_60px_rgba(0,0,0,0.35)]">
          <div className="pz-float h-[160px] w-[160px]">
            <Img src="growth.webp" className="h-full w-full object-contain" />
          </div>
        </A>
        {items.map((item, index) => (
          <A key={item.title} v="right" d={450 + index * 150} className="pz-glass flex items-center gap-5 rounded-2xl p-5">
            <IconBubble icon={item.icon} color={item.color} size={58} dark />
            <div>
              <p className="text-[23px] font-bold leading-tight">{item.title}</p>
              <p className="mt-1 text-[17px] text-white/65">{item.text}</p>
            </div>
          </A>
        ))}
      </div>
      <Footer n={3} dark />
    </div>
  );
}

/* ------------------------------------------ 4. muvofiqlashtirish tizimi */

function Structure() {
  const levels = [
    { icon: Landmark, title: "Respublika darajasi", text: "Milliy darajada boshqaruv", color: "#0f2463" },
    { icon: Building2, title: "Viloyat darajasi", text: "Mintaqaviy muvofiqlashtirish", color: "#2f86eb" },
    { icon: MapPin, title: "Tuman darajasi", text: "Mahalliy nazorat va faoliyat", color: "#22b35b" },
  ];
  return (
    <div className="pz-light absolute inset-0">
      <div className="absolute left-[96px] top-[96px]">
        <Kicker>Tuzilma</Kicker>
        <Title className="mt-6">Muvofiqlashtirish tizimi</Title>
      </div>

      <div className="absolute left-[96px] top-[330px] w-[400px] space-y-10">
        <A v="up" d={300}>
          <p className="font-display text-[110px] font-extrabold leading-none tracking-[-0.03em] text-[#0f2463]">
            <Count to={2134} d={350} />
          </p>
          <p className="mt-2 text-[26px] font-semibold text-[#3b4a6b]">rasmiy a'zo</p>
        </A>
        <A v="up" d={450}>
          <p className="font-display text-[110px] font-extrabold leading-none tracking-[-0.03em] text-[#22b35b]">
            <Count to={140} d={500} />
          </p>
          <p className="mt-2 text-[26px] font-semibold text-[#3b4a6b]">koordinator</p>
        </A>
        <A v="fade" d={700} as="p" className="text-[19px] font-medium text-[#5b6b85]">
          Respublika bo'ylab katta tarmoq
        </A>
      </div>

      <div className="absolute left-[520px] top-[300px] w-[500px]">
        <A v="vline" d={500} className="absolute bottom-[50px] left-[39px] top-[50px] w-[3px] rounded-full bg-gradient-to-b from-[#0f2463] via-[#2f86eb] to-[#22b35b]" />
        <div className="relative space-y-7">
          {levels.map((level, index) => (
            <A key={level.title} v="left" d={400 + index * 220} className="flex items-center gap-6">
              <span
                className="relative z-10 flex h-[80px] w-[80px] shrink-0 items-center justify-center rounded-full text-white shadow-[0_12px_30px_rgba(15,36,99,0.25)] ring-8 ring-[#f7f9fd]"
                style={{ background: level.color }}
              >
                <level.icon className="h-9 w-9" aria-hidden />
              </span>
              <div className="flex-1 rounded-2xl bg-white px-7 py-5 shadow-[0_14px_40px_rgba(15,36,99,0.08)]">
                <p className="text-[26px] font-bold text-[#0b1a3f]">{level.title}</p>
                <p className="mt-1 text-[18px] text-[#5b6b85]">{level.text}</p>
              </div>
            </A>
          ))}
        </div>
      </div>

      <A v="zoom" d={300} className="absolute right-[60px] top-[220px] h-[480px] w-[480px]">
        <div className="pz-spin absolute inset-0 rounded-full border-2 border-dashed border-[#2f86eb]/30" />
        <div className="pz-float-slow absolute inset-[34px] overflow-hidden rounded-full shadow-[0_30px_60px_rgba(15,36,99,0.22)]">
          <Img src="globe.webp" className="h-full w-full scale-[1.02] object-cover" />
        </div>
      </A>
      <Footer n={4} dark={false} />
    </div>
  );
}

/* ------------------------------------------------- 5. OAV faoliyatlari */

function Media() {
  return (
    <div className="pz-dark absolute inset-0">
      <div className="pz-grid-bg absolute inset-0 opacity-40" />
      <div className="absolute left-[96px] top-[96px]">
        <Kicker dark>Axborot</Kicker>
        <Title dark className="mt-6">
          OAV faoliyatlari
        </Title>
      </div>

      <div className="absolute left-[96px] top-[320px] w-[600px] space-y-5">
        <A v="left" d={300} className="pz-shine flex items-end justify-between rounded-3xl bg-gradient-to-br from-[#22b35b] to-[#14843f] p-8 shadow-[0_20px_60px_rgba(34,179,91,0.35)]">
          <div>
            <p className="font-display text-[100px] font-extrabold leading-none">
              <Count to={200} suffix="+" d={400} />
            </p>
            <p className="mt-2 text-[22px] font-semibold text-white/90">video material ishlab chiqildi</p>
          </div>
          <span className="rounded-2xl bg-white/20 px-5 py-3 text-[26px] font-bold italic">8 oy</span>
        </A>
        <A v="left" d={480} className="pz-glass flex items-center gap-5 rounded-2xl p-6">
          <IconBubble icon={Send} color="#7cc0ff" size={60} dark />
          <div>
            <p className="text-[24px] font-bold">Ijtimoiy tarmoqlar</p>
            <p className="mt-1 text-[18px] text-white/65">tarqatishning asosiy usuli</p>
          </div>
        </A>
        <A v="left" d={620} className="pz-glass flex items-center gap-5 rounded-2xl p-6">
          <IconBubble icon={MapPin} color="#22b35b" size={60} dark />
          <div>
            <p className="text-[24px] font-bold">Mintaqaviy kontent</p>
            <p className="mt-1 text-[18px] text-white/65">har bir hudud uchun o'z materiallari</p>
          </div>
        </A>
      </div>

      <A v="zoom" d={350} className="absolute right-[96px] top-[210px] w-[760px]">
        <div className="pz-float-slow overflow-hidden rounded-[32px] shadow-[0_40px_100px_rgba(0,0,0,0.5)] ring-1 ring-white/10">
          <Img src="media.webp" className="block h-auto w-full" />
        </div>
      </A>
      <Footer n={5} dark />
    </div>
  );
}

/* ----------------------------------------------- 6. #StopNarko ta'sir */

function Impact() {
  const cards = [
    { src: "p28.webp", title: "Onlayn targ'ibot", text: "Keng auditoriyani qamrab olish uchun murojaatlar boshlandi", icon: Megaphone },
    { src: "p29.webp", title: "Ommabop kontent", text: "Ijtimoiy tarmoqlar uchun ijodiy va zamonaviy kontent yaratildi", icon: Clapperboard },
    { src: "p30.webp", title: "Yoshlar faoliyati", text: "Yoshlar ishtirokida yaratilgan kontent harakatni kuchaytirdi", icon: Users },
  ];
  return (
    <div className="pz-light absolute inset-0">
      <div className="pz-dark absolute bottom-0 left-0 top-0 w-[520px]">
        <div className="pz-grid-bg absolute inset-0 opacity-40" />
        <div className="absolute left-[80px] top-[96px]">
          <A v="down" d={100} as="p" className="text-[24px] font-extrabold text-[#22b35b]">
            #StopNarko
          </A>
          <A v="up" d={200} as="h2" className="mt-3 font-display text-[60px] font-extrabold leading-[1.02]">
            Ijtimoiy
            <br />
            ta'sir
          </A>
        </div>
        <A v="pop" d={450} className="absolute left-[370px] top-[86px] h-[100px] w-[100px]">
          <Img src="hand-green.webp" className="pz-float h-full w-full object-contain" />
        </A>
        {/* Telefon */}
        <A v="up" d={500} className="absolute left-[110px] top-[330px] h-[520px] w-[270px] rounded-[44px] bg-[#0b0f1e] p-[12px] shadow-[0_30px_80px_rgba(0,0,0,0.6)] ring-2 ring-white/15">
          <div className="absolute left-1/2 top-[18px] z-10 h-[22px] w-[90px] -translate-x-1/2 rounded-full bg-black" />
          <div className="h-full w-full overflow-hidden rounded-[34px]">
            <Img src="p25.webp" className="pz-kb h-full w-full object-cover" />
          </div>
        </A>
      </div>

      <div className="absolute left-[600px] right-[80px] top-[96px]">
        <Kicker>Natija</Kicker>
        <Title className="mt-6 text-[60px]">Harakat ijtimoiy tarmoqlarda</Title>
      </div>

      <div className="absolute left-[600px] right-[80px] top-[330px] grid grid-cols-3 gap-6">
        {cards.map((card, index) => (
          <A key={card.title} v="up" d={350 + index * 160} className="overflow-hidden rounded-3xl bg-white shadow-[0_18px_50px_rgba(15,36,99,0.12)]">
            <div className="h-[290px] overflow-hidden">
              <Img src={card.src} className={cn("h-full w-full object-cover", index % 2 ? "pz-kb-rev" : "pz-kb")} />
            </div>
            <div className="p-6">
              <span className="relative z-10 -mt-14 mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#22b35b] text-white shadow-lg ring-4 ring-white">
                <card.icon className="h-7 w-7" aria-hidden />
              </span>
              <p className="text-[25px] font-bold text-[#0b1a3f]">{card.title}</p>
              <p className="mt-2 text-[17px] leading-snug text-[#5b6b85]">{card.text}</p>
            </div>
          </A>
        ))}
      </div>
      <Footer n={6} dark={false} />
    </div>
  );
}

/* ---------------------------------------------- 7. o'quv sertifikatlari */

function Certificates() {
  return (
    <div className="pz-dark absolute inset-0">
      <div className="pz-grid-bg absolute inset-0 opacity-40" />
      <div className="absolute left-[96px] top-[96px] w-[600px]">
        <Kicker dark>Ta'lim</Kicker>
        <Title dark className="mt-6">
          O'quv seminarlari
        </Title>
        <A v="blur" d={320} className="mt-14 whitespace-nowrap font-display text-[150px] font-extrabold leading-[0.9] tracking-[-0.04em]">
          <Grad from="#ffffff" to="#7cc0ff">
            <Count to={10000} d={400} />+
          </Grad>
        </A>
        <A v="up" d={550} as="p" className="mt-6 text-[30px] font-medium leading-snug text-white/85">
          yosh o'quv seminari yakunida <b className="text-white">sertifikatga</b> ega bo'ldi
        </A>
        <A v="up" d={700} className="mt-9 flex items-center gap-4 text-[19px] text-white/65">
          <QrCode className="h-7 w-7 text-[#7cc0ff]" aria-hidden />
          Har bir sertifikat QR-kod orqali tekshiriladi
        </A>
      </div>

      <A v="tilt" d={350} className="absolute right-[100px] top-[170px] w-[760px]">
        <div className="pz-shine rounded-2xl bg-white p-3 shadow-[0_50px_120px_rgba(0,0,0,0.55)]">
          <Img src="p32.webp" className="block h-auto w-full rounded-xl" />
        </div>
      </A>
      <A v="pop" d={900} className="absolute bottom-[90px] right-[90px] h-[130px] w-[130px]">
        <Img src="hand-blue.webp" className="pz-float h-full w-full object-contain" />
      </A>
      <Footer n={7} dark />
    </div>
  );
}

/* ------------------------------------------------- 8. frontofis.uz */

function Platform() {
  const features = [
    { icon: FileBarChart, text: "Hisobotlar va topshiriqlar" },
    { icon: Trophy, text: "Reyting va baholash" },
    { icon: ShieldCheck, text: "Guvohnoma va QR-sertifikatlar" },
    { icon: MapIcon, text: "Hududlar bo'yicha interaktiv xarita" },
  ];
  return (
    <div className="pz-light absolute inset-0">
      <div className="pz-grid-bg-light absolute inset-0 opacity-70" />
      <A v="left" d={250} className="absolute left-[80px] top-[150px] w-[820px]">
        <div className="overflow-hidden rounded-2xl bg-white shadow-[0_40px_100px_rgba(15,36,99,0.25)] ring-1 ring-[#0b1a3f]/10">
          <div className="flex items-center gap-2 border-b border-[#0b1a3f]/10 bg-[#eef3fb] px-5 py-3">
            <span className="h-3.5 w-3.5 rounded-full bg-[#ff5f57]" />
            <span className="h-3.5 w-3.5 rounded-full bg-[#febc2e]" />
            <span className="h-3.5 w-3.5 rounded-full bg-[#28c840]" />
            <span className="ml-4 flex-1 rounded-full bg-white px-4 py-1.5 text-[15px] font-medium text-[#5b6b85]">
              🔒 frontofis.uz
            </span>
          </div>
          <div className="h-[520px] overflow-hidden">
            <Img src="p33.webp" className="pz-kb-rev block h-auto w-full origin-top" />
          </div>
        </div>
      </A>

      <div className="absolute right-[96px] top-[150px] w-[560px]">
        <Kicker>Raqamli platforma</Kicker>
        <A v="up" d={200} className="mt-7 inline-block rounded-2xl bg-[#1f5fd1] px-7 py-4 font-display text-[64px] font-extrabold leading-none text-white shadow-[0_20px_50px_rgba(31,95,209,0.35)]">
          frontofis.uz
        </A>
        <A v="up" d={350} as="p" className="mt-8 text-[24px] leading-[1.5] text-[#3b4a6b]">
          <b className="text-[#1f5fd1]">Yoshlar Front Ofisi</b> a'zolari faoliyatini tartibga solish, tizimlashtirish va
          zamonaviy tarzda oshkor qilish maqsadida ishlab chiqildi.
        </A>
        <div className="mt-9 grid grid-cols-2 gap-4">
          {features.map((feature, index) => (
            <A key={feature.text} v="up" d={500 + index * 110} className="flex items-center gap-3 rounded-2xl bg-white p-4 shadow-[0_10px_30px_rgba(15,36,99,0.08)]">
              <IconBubble icon={feature.icon} size={46} />
              <span className="text-[17px] font-semibold leading-tight text-[#0b1a3f]">{feature.text}</span>
            </A>
          ))}
        </div>
      </div>
      <Footer n={8} dark={false} />
    </div>
  );
}

/* --------------------------------------------- 9. podkastlar va holatlar */

function Podcasts() {
  const items = [
    { icon: Mic, title: "Sobiq giyohvandning hayotiy hikoyasi", text: "Haqiqiy tajriba, haqiqiy ogohlantirish", color: "#22b35b" },
    { icon: PlayCircle, title: "Hayotiy misollar — yoshlarga murojaat", text: "Haqiqiy odamlar, haqiqiy natijalar", color: "#2f86eb" },
    { icon: ShieldAlert, title: "Ogohlantiruvchi mazmun", text: "Giyohvandlikning haqiqiy oqibatlari", color: "#ef4444" },
  ];
  return (
    <div className="pz-light absolute inset-0">
      <div className="absolute left-[96px] top-[96px] w-[640px]">
        <Kicker color="#22b35b">OAV faoliyati</Kicker>
        <Title className="mt-6">
          Podkastlar va
          <br />
          real holatlar
        </Title>
        <div className="mt-12 space-y-5">
          {items.map((item, index) => (
            <A key={item.title} v="left" d={350 + index * 160} className="flex items-center gap-5 rounded-2xl bg-white p-6 shadow-[0_14px_40px_rgba(15,36,99,0.08)]">
              <IconBubble icon={item.icon} color={item.color} size={60} />
              <div>
                <p className="text-[23px] font-bold text-[#0b1a3f]">{item.title}</p>
                <p className="mt-1 text-[18px] text-[#5b6b85]">{item.text}</p>
              </div>
            </A>
          ))}
        </div>
      </div>

      <div className="absolute right-[80px] top-[80px] w-[740px] space-y-6">
        <A v="right" d={250} className="h-[360px] overflow-hidden rounded-3xl shadow-[0_24px_60px_rgba(15,36,99,0.25)]">
          <Img src="p37.webp" className="pz-kb h-full w-full object-cover" />
        </A>
        <A v="right" d={420} className="ml-[80px] h-[360px] overflow-hidden rounded-3xl shadow-[0_24px_60px_rgba(15,36,99,0.25)]">
          <Img src="p38.webp" className="pz-kb-rev h-full w-full object-cover" />
        </A>
      </div>
      <A v="pop" d={650} className="absolute right-[740px] top-[400px] flex h-[96px] w-[96px] items-center justify-center rounded-full bg-[#22b35b] text-white shadow-[0_16px_40px_rgba(34,179,91,0.45)]">
        <Mic className="h-11 w-11" aria-hidden />
      </A>
      <Footer n={9} dark={false} />
    </div>
  );
}

/* ---------------------------------------------------- 10. qizil zonalar */

const ZONE_PHOTOS = [
  { src: "p46.webp", x: 140, y: 40, s: 150 },
  { src: "p53.webp", x: 330, y: 0, s: 120 },
  { src: "p60.webp", x: 500, y: 30, s: 160 },
  { src: "p64.webp", x: 30, y: 210, s: 130 },
  { src: "p54.webp", x: 230, y: 200, s: 190 },
  { src: "p67.webp", x: 470, y: 230, s: 140 },
  { src: "p58.webp", x: 620, y: 200, s: 120 },
  { src: "p70.webp", x: 80, y: 390, s: 160 },
  { src: "p52.webp", x: 290, y: 420, s: 130 },
  { src: "p65.webp", x: 450, y: 400, s: 150 },
  { src: "p71.webp", x: 620, y: 360, s: 130 },
  { src: "p63.webp", x: 0, y: 70, s: 100 },
];

function RedZones() {
  const cards = [
    { icon: Radar, title: "Monitoring", text: "Doimiy kuzatuv va nazorat" },
    { icon: Eraser, title: "Tozalash", text: "Xavfli hududlarda tartib va xavfsizlik" },
    { icon: BarChart3, title: "Tahlil", text: "Ma'lumotlarga asoslangan xavfni baholash" },
  ];
  return (
    <div
      className="absolute inset-0 text-white"
      style={{
        background:
          "radial-gradient(900px 700px at 35% 55%, rgba(239,68,68,0.22), transparent 60%), linear-gradient(160deg, #0b0f24 0%, #141a3a 100%)",
      }}
    >
      <div className="pz-grid-bg absolute inset-0 opacity-40" />
      <div className="absolute left-[96px] top-[80px] flex items-center gap-6">
        <div>
          <Kicker dark color="#f87171">
            Nazorat va xavfsizlik
          </Kicker>
          <Title dark className="mt-5">
            Qizil zonalar
          </Title>
        </div>
        <A v="pop" d={450} className="h-[110px] w-[110px]">
          <Img src="hand-red.webp" className="pz-float h-full w-full object-contain" />
        </A>
      </div>

      {/* Foto-mozaika */}
      <A v="fade" d={200} className="absolute left-[96px] top-[290px] h-[560px] w-[790px]">
        <svg className="absolute inset-0 h-full w-full" viewBox="0 0 790 560" aria-hidden>
          {ZONE_PHOTOS.slice(0, -1).map((photo, index) => {
            const next = ZONE_PHOTOS[(index + 4) % ZONE_PHOTOS.length];
            return (
              <line
                key={index}
                x1={photo.x + photo.s / 2}
                y1={photo.y + photo.s / 2}
                x2={next.x + next.s / 2}
                y2={next.y + next.s / 2}
                stroke="rgba(248,113,113,0.35)"
                strokeWidth="2"
                strokeDasharray="6 8"
              />
            );
          })}
        </svg>
        {ZONE_PHOTOS.map((photo, index) => (
          <A
            key={photo.src}
            v="pop"
            d={300 + index * 70}
            className="absolute overflow-hidden rounded-full ring-4 ring-[#ef4444]/70 shadow-[0_12px_30px_rgba(0,0,0,0.5)]"
            style={{ left: photo.x, top: photo.y, width: photo.s, height: photo.s }}
          >
            <Img src={photo.src} className="h-full w-full object-cover" />
          </A>
        ))}
      </A>

      <div className="absolute right-[96px] top-[120px] w-[540px]">
        <A v="blur" d={300} className="font-display text-[150px] font-extrabold leading-none tracking-[-0.03em] text-[#f87171]">
          <Count to={150} suffix="+" d={400} />
        </A>
        <A v="up" d={450} as="p" className="mt-2 text-[28px] font-semibold text-white/85">
          aniqlangan qizil zona
        </A>
        <div className="mt-10 space-y-4">
          {cards.map((card, index) => (
            <A key={card.title} v="right" d={550 + index * 150} className="flex items-center gap-5 rounded-2xl bg-white p-5 text-[#0b1a3f] shadow-[0_14px_40px_rgba(0,0,0,0.35)]">
              <span className="pz-pulse flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-[#fee2e2] text-[#dc2626]" style={{ ["--p" as string]: `${index * 0.6}s` }}>
                <card.icon className="h-7 w-7" aria-hidden />
              </span>
              <div>
                <p className="text-[23px] font-bold">{card.title}</p>
                <p className="mt-0.5 text-[17px] text-[#5b6b85]">{card.text}</p>
              </div>
            </A>
          ))}
        </div>
        <A v="fade" d={1100} as="p" className="mt-7 text-[17px] italic leading-snug text-white/60">
          Yoshlar Front Ofisi a'zolari tomonidan aniqlanib, xavfsiz hududga aylantirildi.
        </A>
      </div>
    </div>
  );
}

/* ------------------------------------------------------ 11. yillik reja */

const PLAN = [
  ["Yanvar", "Tuzilmalarni shakllantirish va sardorlarni tayinlash"],
  ["Fevral", "Giyohvandlikka qarshi o'quv-seminarlar"],
  ["Mart", "OAV va ijtimoiy tarmoqlarda media targ'ibot"],
  ["Aprel", "Ta'lim muassasalarida viktorina va aksiyalar"],
  ["May", "«Sog'lom yoshlik» sport musobaqalari"],
  ["Iyun", "Mahalla va oromgohlarda fleshmoblar"],
  ["Iyul", "Jazo muassasalariga profilaktik tashriflar"],
  ["Avgust", "«Kinofilmlar karvoni» namoyishlari"],
  ["Sentabr", "«Giyohvandlikka 10 ta sabab» roliklar tanlovi"],
  ["Oktabr", "Eng yaxshi targ'ibot materiallari namoyishi"],
  ["Noyabr", "Respublika yoshlar forumi"],
  ["Dekabr", "«Jasorat maktabi» va yil yakuni — taqdirlash"],
];

function YearPlan() {
  const now = new Date();
  const current = now.getFullYear() === 2026 ? now.getMonth() : -1;
  return (
    <div className="pz-light absolute inset-0">
      <div className="pz-grid-bg-light absolute inset-0 opacity-60" />
      <div className="absolute left-[96px] right-[300px] top-[80px]">
        <Kicker>Yo'l xaritasi</Kicker>
        <Title className="mt-5 text-[52px] leading-[1.08]">2026-yil davomida «Yoshlar Front Ofisi» faoliyati</Title>
      </div>
      <A v="zoom" d={300} className="absolute right-[96px] top-[60px] h-[200px] w-[200px]">
        <Img src="goal.webp" className="pz-float h-full w-full object-contain" />
      </A>

      <div className="absolute left-[96px] right-[96px] top-[262px] grid grid-cols-4 gap-5">
        {PLAN.map(([month, text], index) => {
          const isNow = index === current;
          return (
            <A
              key={month}
              v="pop"
              d={250 + index * 70}
              className={cn(
                "relative min-h-[168px] rounded-2xl p-6 shadow-[0_12px_32px_rgba(15,36,99,0.08)]",
                isNow ? "bg-gradient-to-br from-[#0f2463] to-[#2f86eb] text-white" : "bg-white",
              )}
            >
              <div className="flex items-center justify-between">
                <span className={cn("font-display text-[24px] font-extrabold", isNow ? "text-white" : "text-[#2f86eb]")}>
                  {month}
                </span>
                <span className={cn("font-display text-[18px] font-bold tabular-nums", isNow ? "text-white/60" : "text-[#0b1a3f]/25")}>
                  {String(index + 1).padStart(2, "0")}
                </span>
              </div>
              <p className={cn("mt-3 text-[19px] font-medium leading-snug", isNow ? "text-white/90" : "text-[#3b4a6b]")}>{text}</p>
              {isNow && (
                <span className="absolute -top-3 right-4 inline-flex items-center gap-1 rounded-full bg-[#22b35b] px-3 py-1 text-[13px] font-bold text-white shadow">
                  <CalendarCheck className="h-3.5 w-3.5" aria-hidden />
                  Hozir
                </span>
              )}
            </A>
          );
        })}
      </div>
      <Footer n={11} dark={false} />
    </div>
  );
}

/* ------------------------------------------------- 12–15. foto-hisobotlar */

function Story({
  n,
  tag,
  title,
  text,
  children,
}: {
  n: number;
  tag: string;
  title: ReactNode;
  text: string;
  children: ReactNode;
}) {
  return (
    <div className="pz-dark absolute inset-0">
      <div className="absolute left-[96px] top-[96px] w-[420px]">
        <Kicker dark>{tag}</Kicker>
        <A v="up" d={150} as="h2" className="mt-6 font-display text-[52px] font-extrabold leading-[1.05]">
          {title}
        </A>
        <A v="up" d={320} as="p" className="mt-7 text-[21px] leading-[1.55] text-white/75">
          {text}
        </A>
      </div>
      <A v="up" d={600} className="absolute bottom-[110px] left-[96px] flex items-center gap-4">
        <Img src="hand-blue.webp" className="pz-float h-[72px] w-[72px] object-contain" />
        <div>
          <p className="text-[22px] font-extrabold text-[#7cc0ff]">#StopNarko</p>
          <p className="text-[16px] font-medium text-white/55">Yoshlar Front Ofisi faoliyatidan lavhalar</p>
        </div>
      </A>
      <div className="absolute bottom-[90px] left-[580px] right-[80px] top-[80px]">{children}</div>
      <Footer n={n} dark />
    </div>
  );
}

function Photo({ src, d, className, rev = false }: { src: string; d: number; className?: string; rev?: boolean }) {
  return (
    <A v="zoom" d={d} className={cn("overflow-hidden rounded-2xl shadow-[0_20px_50px_rgba(0,0,0,0.45)] ring-1 ring-white/10", className)}>
      <Img src={src} className={cn("h-full w-full object-cover", rev ? "pz-kb-rev" : "pz-kb")} />
    </A>
  );
}

function StoryQuest() {
  return (
    <Story
      n={12}
      tag="Toshkent shahri"
      title={
        <>
          «Maxfiy Front»
          <br />
          <Grad>detektiv kvesti</Grad>
        </>
      }
      text="Yoshlar Front Ofisi tomonidan tashkil etilgan «Maxfiy Front» interaktiv kvesti yoshlar o'rtasida jinoyatchilik va zararli illatlarning oldini olish, tahliliy fikrlashni rivojlantirish hamda jamoaviy hamkorlik ko'nikmalarini mustahkamlash maqsadida yuqori saviyada o'tkazildi."
    >
      <div className="grid h-full grid-cols-[1.45fr_1fr_1fr] grid-rows-2 gap-4">
        <Photo src="c78-1.webp" d={250} />
        <Photo src="c78-2.webp" d={400} className="row-span-2" rev />
        <Photo src="c78-3.webp" d={550} className="row-span-2" />
        <Photo src="c78-4.webp" d={700} rev />
      </div>
    </Story>
  );
}

function StoryLife() {
  return (
    <Story
      n={13}
      tag="Toshkent shahri"
      title={
        <>
          «Hayotni
          <br />
          <Grad>tanla!</Grad>» aksiyasi
        </>
      }
      text="O'zbekiston davlat jahon tillari universitetida giyohvandlikning oldini olishga qaratilgan «Hayotni tanla!» keng qamrovli oylik aksiyasi doirasida yakuniy tadbir tashkil etildi."
    >
      <div className="grid h-full grid-cols-2 grid-rows-2 gap-4">
        <Photo src="c79-1.webp" d={250} />
        <Photo src="c79-2.webp" d={380} rev />
        <Photo src="c79-3.webp" d={510} rev />
        <Photo src="c79-4.webp" d={640} />
      </div>
    </Story>
  );
}

function StoryRaids() {
  return (
    <Story
      n={14}
      tag="Profilaktika"
      title={
        <>
          Hududlarda
          <br />
          <Grad>profilaktik reydlar</Grad>
        </>
      }
      text="Front ofis a'zolari aholi orasida tarqatma materiallar ulashdi, devorlardagi giyohvandlik reklamalarini o'chirdi va xavfli hududlarni tozalashda faol ishtirok etdi."
    >
      <div className="grid h-full grid-cols-[1fr_1fr_0.95fr] grid-rows-2 gap-4">
        <Photo src="c80-1.webp" d={250} className="col-span-2" />
        <Photo src="c80-2.webp" d={400} className="row-span-2" rev />
        <Photo src="c80-3.webp" d={550} rev />
        <Photo src="c80-4.webp" d={700} />
      </div>
    </Story>
  );
}

function StoryLaunch() {
  return (
    <Story
      n={15}
      tag="Toshkent shahri"
      title={
        <>
          Yakkasaroy tumanida
          <br />
          <Grad>guruh tashkil etildi</Grad>
        </>
      }
      text="Yakkasaroy tumanida «Yoshlar Front Ofisi» guruhining tashkil etilishiga bag'ishlangan tantanali tadbir bo'lib o'tdi. Yangi a'zolarga guvohnomalar topshirildi."
    >
      <div className="grid h-full grid-cols-3 grid-rows-2 gap-4">
        {[1, 2, 3, 4, 5, 6].map((index) => (
          <Photo key={index} src={`c81-${index}.webp`} d={220 + index * 110} rev={index % 2 === 0} />
        ))}
      </div>
    </Story>
  );
}

/* ------------------------------------------------------- 16. aloqa */

function useQr(text: string) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    void QRCode.toDataURL(text, { width: 360, margin: 1, color: { dark: "#0b1a3f", light: "#ffffff" } }).then(setUrl);
  }, [text]);
  return url;
}

function Contact() {
  const qr = useQr("https://frontofis.uz");
  const rows = [
    { icon: MapPin, label: "Manzil", value: "Toshkent sh., Alisher Navoiy ko'chasi, 11A" },
    { icon: Phone, label: "Telefon", value: "+998 91 689 13 17" },
    { icon: Send, label: "Telegram", value: "@YoshlarFrontOfisi" },
    { icon: Instagram, label: "Instagram", value: "Yoshlar Front Ofisi" },
    { icon: Globe, label: "Sayt", value: "frontofis.uz" },
  ];
  return (
    <div className="pz-dark absolute inset-0">
      <div className="pz-grid-bg absolute inset-0 opacity-40" />
      <div className="absolute left-[96px] top-[96px] w-[760px]">
        <Kicker dark>Aloqa</Kicker>
        <Title dark className="mt-6">
          Biz bilan bog'laning
        </Title>
        <div className="mt-12 space-y-4">
          {rows.map((row, index) => (
            <A key={row.label} v="left" d={300 + index * 120} className="pz-glass flex items-center gap-5 rounded-2xl px-6 py-4">
              <IconBubble icon={row.icon} color="#7cc0ff" size={52} dark />
              <div>
                <p className="text-[14px] font-semibold uppercase tracking-[0.2em] text-white/50">{row.label}</p>
                <p className="text-[24px] font-bold">{row.value}</p>
              </div>
            </A>
          ))}
        </div>
      </div>

      <div className="absolute right-[96px] top-[120px] flex w-[520px] flex-col items-center text-center">
        <A v="pop" d={300} className="h-[190px] w-[190px]">
          <Img src="hand-blue.webp" className="pz-float h-full w-full object-contain" />
        </A>
        <A v="blur" d={500} as="p" className="mt-4 font-display text-[92px] font-extrabold leading-none">
          <Grad>Rahmat!</Grad>
        </A>
        <A v="up" d={650} as="p" className="mt-4 text-[24px] text-white/75">
          E'tiboringiz uchun rahmat
        </A>
        <A v="zoom" d={850} className="mt-10 rounded-3xl bg-white p-4 shadow-[0_24px_70px_rgba(0,0,0,0.45)]">
          {qr ? <img src={qr} alt="frontofis.uz" className="h-[180px] w-[180px]" /> : <div className="h-[180px] w-[180px]" />}
        </A>
        <A v="fade" d={1000} as="p" className="mt-4 flex items-center gap-2 text-[17px] font-semibold text-white/60">
          <Smartphone className="h-5 w-5" aria-hidden />
          Kamerani QR-kodga tuting
        </A>
      </div>
    </div>
  );
}

/* --------------------------------------------------------- ro'yxat */

export const SLIDES: SlideDef[] = [
  { id: "cover", title: "Yoshlar Front Ofisi", thumb: "c81-2.webp", dark: true, assets: ["c81-2.webp", "kids.webp", "logo.webp"], render: () => <Cover /> },
  { id: "expected", title: "Kutilayotgan natijalar", thumb: "ideas.webp", dark: false, assets: ["ideas.webp"], render: () => <Expected /> },
  { id: "current", title: "Amaldagi natijalar", thumb: "growth.webp", dark: true, assets: ["growth.webp"], render: () => <Current /> },
  { id: "structure", title: "Muvofiqlashtirish tizimi", thumb: "globe.webp", dark: false, assets: ["globe.webp"], render: () => <Structure /> },
  { id: "media", title: "OAV faoliyatlari", thumb: "media.webp", dark: true, assets: ["media.webp"], render: () => <Media /> },
  { id: "impact", title: "#StopNarko — ijtimoiy ta'sir", thumb: "p28.webp", dark: false, assets: ["hand-green.webp", "p25.webp", "p28.webp", "p29.webp", "p30.webp"], render: () => <Impact /> },
  { id: "certificates", title: "O'quv seminarlari", thumb: "p32.webp", dark: true, assets: ["p32.webp", "hand-blue.webp"], render: () => <Certificates /> },
  { id: "platform", title: "frontofis.uz platformasi", thumb: "p33.webp", dark: false, assets: ["p33.webp"], render: () => <Platform /> },
  { id: "podcasts", title: "Podkastlar va real holatlar", thumb: "p37.webp", dark: false, assets: ["p37.webp", "p38.webp"], render: () => <Podcasts /> },
  { id: "red-zones", title: "Qizil zonalar", thumb: "p54.webp", dark: true, assets: ["hand-red.webp", ...ZONE_PHOTOS.map((photo) => photo.src)], render: () => <RedZones /> },
  { id: "plan", title: "2026-yil rejasi", thumb: "goal.webp", dark: false, assets: ["goal.webp"], render: () => <YearPlan /> },
  { id: "quest", title: "«Maxfiy Front» kvesti", thumb: "c78-1.webp", dark: true, assets: ["c78-1.webp", "c78-2.webp", "c78-3.webp", "c78-4.webp", "hand-blue.webp"], render: () => <StoryQuest /> },
  { id: "choose-life", title: "«Hayotni tanla!» aksiyasi", thumb: "c79-1.webp", dark: true, assets: ["c79-1.webp", "c79-2.webp", "c79-3.webp", "c79-4.webp", "hand-blue.webp"], render: () => <StoryLife /> },
  { id: "raids", title: "Profilaktik reydlar", thumb: "c80-1.webp", dark: true, assets: ["c80-1.webp", "c80-2.webp", "c80-3.webp", "c80-4.webp", "hand-blue.webp"], render: () => <StoryRaids /> },
  { id: "yakkasaroy", title: "Yakkasaroy tumanida guruh", thumb: "c81-2.webp", dark: true, assets: ["c81-1.webp", "c81-2.webp", "c81-3.webp", "c81-4.webp", "c81-5.webp", "c81-6.webp", "hand-blue.webp"], render: () => <StoryLaunch /> },
  { id: "contact", title: "Biz bilan bog'laning", thumb: "hand-blue.webp", dark: true, assets: ["hand-blue.webp"], render: () => <Contact /> },
];

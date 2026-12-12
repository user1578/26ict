import { attractionPhoto, destinationImages, travelPhotos, type TravelPhoto } from './travelPhotos.ts'

const creativeCommons = 'https://creativecommons.org/licenses/'
const commons = 'https://commons.wikimedia.org/wiki/File:'

export const landscapeArtwork: TravelPhoto = {
  src: 'backgrounds/ink-landscape.webp', caption: '山水画局部 · 通用配图', focus: '50% 44%',
  author: '佚名 · 纽约大都会艺术博物馆藏', source: 'https://www.metmuseum.org/art/collection/search/51293',
  license: '公有领域', licenseUrl: 'https://www.metmuseum.org/policies/image-resources',
}

const guilin: TravelPhoto = {
  src: 'backgrounds/guilin-dawn.webp', width: 1920, compact: { src: 'backgrounds/guilin-dawn-900.webp', width: 900 }, caption: '广西桂林 · 相公山望漓江', focus: '58% 50%',
  author: 'Rod Waddington', source: `${commons}Sunrise_at_Xianggong,_China.jpg`, license: 'CC BY-SA 2.0', licenseUrl: `${creativeCommons}by-sa/2.0/`,
}
export const hangzhouGarden: TravelPhoto = {
  src: 'cards/hangzhou-garden.webp', caption: '杭州西湖 · 郭庄园林', focus: '50% 56%',
  author: 'G41rn8', source: `${commons}Hangzhou_2009_1584.jpg`, license: 'CC BY-SA 4.0', licenseUrl: `${creativeCommons}by-sa/4.0/`,
}
const huangshan: TravelPhoto = {
  src: 'banners/huangshan.webp', width: 1600, compact: { src: 'banners/huangshan-800.webp', width: 800 },
  caption: '安徽黄山 · 云海与峰峦', focus: '58% 47%', author: 'Ephemeral Impressions',
  source: `${commons}Huangshan_(30670155061).jpg`, license: 'CC BY-SA 2.0', licenseUrl: `${creativeCommons}by-sa/2.0/`,
}
const jingdezhen: TravelPhoto = {
  src: 'banners/jingdezhen.webp', width: 1600, compact: { src: 'banners/jingdezhen-800.webp', width: 800 },
  caption: '江西景德镇 · 制瓷作坊', focus: '62% 55%', author: 'ping lin',
  source: `${commons}Changjiang,_Jingdezhen,_Jiangxi,_China_-_panoramio_(1).jpg`, license: 'CC BY-SA 3.0', licenseUrl: `${creativeCommons}by-sa/3.0/`,
}
const dongpoPork: TravelPhoto = {
  src: 'cards/dongpo-pork.webp', caption: '东坡肉 · 菜品参考', focus: '50% 59%', author: 'Pauloleong2002',
  source: `${commons}Dongpo_pork_(a_Hangzhou_dish).jpg`, license: 'CC BY-SA 4.0', licenseUrl: `${creativeCommons}by-sa/4.0/`,
}

export const homeCovers = [
  { label: '海边', photo: travelPhotos.shoreLight },
  { label: '山湖', photo: travelPhotos.mountainLake },
  { label: '杭州', photo: travelPhotos.hangzhou },
  { label: '丽江', photo: travelPhotos.lijiang },
  { label: '旷野', photo: travelPhotos.desertRidge },
]

export const homeDestinations = [
  { city: '丽江', title: '看雪山倒映在湖面', photo: travelPhotos.lijiang },
  { city: '厦门', title: '过海，去岛上走走', photo: travelPhotos.xiamen },
  { city: '杭州', title: '绕着西湖慢慢走', photo: travelPhotos.hangzhou },
  { city: '敦煌', title: '去沙丘上等日落', photo: travelPhotos.dunhuang },
  { city: '桂林', title: '沿漓江等一场天亮', photo: travelPhotos.guilin },
  { city: '黄山', title: '往云深处走', photo: huangshan },
  { city: '景德镇', title: '在窑火旁看瓷器成形', photo: jingdezhen },
]

interface CityProfile {
  region?: string
  line: string
  citation?: { label: string; url: string }
  intro: string
  specialties: string[]
  foodSearch: string
  eatingArea?: string
  stayNote?: string
  banner?: TravelPhoto
  itineraryPhoto?: TravelPhoto
  foodPhoto?: TravelPhoto
  foodFeature?: { photo: TravelPhoto; title: string; description: string }
}

const profiles: Record<string, CityProfile> = {
  杭州: {
    region: '浙江', line: '欲把西湖比西子，淡妆浓抹总相宜。',
    citation: { label: '苏轼《饮湖上初晴后雨二首·其二》', url: 'https://dnr.yn.gov.cn/html/2024/ziranziyuanxinxi_0313/45778.html' },
    intro: '沿着西湖走一段，拐进茶园或老街。想多看一面杭州，也可以留半天给运河边。',
    specialties: ['龙井虾仁', '东坡肉', '片儿川', '葱包桧'], foodSearch: '杭帮菜', eatingArea: '想吃一顿杭帮菜，可以从湖滨或河坊街一带找起。',
    stayNote: '湖滨靠近西湖，武林广场一带换乘更方便。根据第一天和最后一天的安排选一处，少折返。',
    itineraryPhoto: hangzhouGarden,
    foodFeature: { photo: dongpoPork, title: '留一顿给馆子里的东坡肉', description: '适合和同行的人分着吃。想简单解决一餐，也可以在老街找一碗片儿川。' },
  },
  桂林: {
    region: '广西', line: '等晨雾散开，再沿漓江慢慢走。',
    intro: '漓江绕过一座座石峰，山脚下就是村庄和田野。想沿江走远一点，可以专留一天去阳朔。',
    specialties: ['桂林米粉', '啤酒鱼', '恭城油茶'], foodSearch: '桂林米粉', eatingArea: '市区早餐可找一家米粉店，去阳朔时再看看沿街的啤酒鱼。',
    stayNote: '想逛市区可先看两江四湖周边，想早起沿江走可以另看阳朔。记得留出两地之间的路程。',
  },
  南京: {
    region: '江苏', line: '从梧桐树下走到秦淮河边。', intro: '城墙内外各有一段可走的路。白天找一座博物馆，入夜再到秦淮河边看灯。',
    specialties: ['鸭血粉丝汤', '盐水鸭', '梅花糕'], foodSearch: '南京小吃', eatingArea: '想一次多尝几样，可以从老门东和夫子庙周边找起。',
    stayNote: '新街口适合把地铁当作主力。想在秦淮河边多逛一会儿，可以看看三山街一带。',
  },
  黄山: {
    region: '安徽', line: '山里有云，山下有瓦。', intro: '把登山和逛徽州古村放在不同的日子。上山那天多留一些接驳时间，遇到能见度差也方便调整。',
    specialties: ['毛豆腐', '臭鳜鱼', '黄山烧饼'], foodSearch: '徽菜', eatingArea: '从屯溪一带找徽菜馆。登山当天可早点吃早餐，随身带一点补给。',
    stayNote: '第二天要登山可先看南大门接驳点附近；以高铁进出或走访古城，可看看车站与老城之间的住处。', banner: huangshan,
  },
  景德镇: {
    region: '江西', line: '沿着瓷器的来路，逛一天。', intro: '把博物馆和制瓷街区分开走。看展之余，留些时间在作坊和街边慢慢逛。',
    specialties: ['冷粉', '饺子粑', '碱水粑'], foodSearch: '景德镇小吃', eatingArea: '早上可以找一份冷粉，逛陶瓷街区时就近安排正餐。',
    stayNote: '逛陶瓷街区可先看陶溪川周边。安排早班车时，记得核对从酒店到车站的用时。', banner: jingdezhen,
  },
  阳朔县: {
    region: '广西', line: '在山脚下，沿江慢慢走。', intro: '漓江与田野间适合留一整天走走。想坐船或遇龙河漂流，出发前再看当天的运营安排。',
    specialties: ['啤酒鱼', '桂林米粉', '田螺酿'], foodSearch: '啤酒鱼', eatingArea: '早点可就近吃碗米粉，逛完江边再找一家啤酒鱼馆。',
    stayNote: '想步行去餐馆可以先看县城，想早起看田野可以看看遇龙河附近。', banner: guilin,
  },
  南昌: {
    region: '江西', line: '落霞与孤鹜齐飞，秋水共长天一色。',
    citation: { label: '王勃《滕王阁序》', url: 'https://dhq.nc.gov.cn/dhqrmzf/dhfctpk/202010/5de41659934e42f6842c956dfabdbb0c.shtml' },
    intro: '赣江把城市分成两岸。可以先去老城走走，傍晚到江边，等天光慢慢落下来。',
    specialties: ['南昌拌粉', '瓦罐汤', '白糖糕'], foodSearch: '南昌拌粉', eatingArea: '找拌粉和瓦罐汤，可以先看看老城的小吃街和早餐铺。',
  },
  重庆: {
    line: '走过山城的坡坎，去江边等万家灯火。', intro: '同一条街有时要从不同楼层进出。每天留一点接驳时间，也留一点随意走走的时间。',
    specialties: ['重庆小面', '火锅', '酸辣粉'], foodSearch: '重庆小面', stayNote: '优先看靠近轨道站的住处，再核对从站口到酒店是不是有长坡或台阶。',
  },
  武汉: {
    region: '湖北', line: '早上去过早，傍晚去江边。', intro: '江河把三镇连在一起。把东湖和老城留在各自的一天，能少花些时间过江。',
    specialties: ['热干面', '三鲜豆皮', '面窝'], foodSearch: '武汉过早', eatingArea: '早起在老城区找一家早餐铺，热干面和豆皮都适合边逛边吃。',
  },
  成都: {
    region: '四川', line: '留个下午，坐下来喝杯茶。', intro: '在公园和街巷之间走走。想尝不同口味，可以把一顿正餐留给川菜，再找间街边小店。',
    specialties: ['担担面', '钟水饺', '川味火锅'], foodSearch: '成都小吃',
  },
  丽江: {
    line: '早上去看雪山，晚些再逛古城。', intro: '挑一个晴早去黑龙潭，沿着水边看雪山。回到古城，不妨把下午留给街巷和小店。',
    specialties: ['鸡豆凉粉', '丽江粑粑'], foodSearch: '丽江小吃',
  },
  厦门: {
    line: '海风吹过来，脚步也慢下来。', intro: '可以留半天给鼓浪屿，也可以在岛内沿海边走走。想过海的话，先看一下当天的船班。',
    specialties: ['沙茶面', '花生汤'], foodSearch: '厦门小吃',
  },
  敦煌: {
    line: '太阳低下来时，沙丘的光也柔下来。', intro: '把逛石窟和去沙丘放在不同时段。早晚温差大，出门前记得看看天气。',
    specialties: ['驴肉黄面', '杏皮茶'], foodSearch: '敦煌小吃',
  },
  北京: {
    line: '把一场看展和一段胡同步行放在同一天。', intro: '喜欢古建可以从中轴线走起，也可以选一个下午去公园坐坐。热门场馆出发前先查预约。',
    specialties: ['北京烤鸭', '炸酱面'], foodSearch: '北京烤鸭',
  },
  广州: {
    line: '早起喝杯茶，再去江边散步。', intro: '可以在老街逛半天，再到珠江边看城市。想喝早茶，给早点和等位留些时间。',
    specialties: ['虾饺', '肠粉', '叉烧包'], foodSearch: '广式早茶',
  },
}

const ordinaryProfile: CityProfile = {
  line: '按自己的节奏，逛一逛这座城。',
  intro: '先看看每天要走的路和要留的时间，再挑一处顺路的餐馆或住处。',
  specialties: [], foodSearch: '地方小吃',
}

export function destinationProfile(city: string, address?: string | null): CityProfile {
  const name = city.trim().replace(/市$|特别行政区$/u, '').replaceAll('臺', '台')
  const key = name === '阳朔' ? '阳朔县' : name
  const profile = Object.hasOwn(profiles, key) ? profiles[key]! : ordinaryProfile
  const images = destinationImages(key, address ?? profile.region)
  return {
    ...profile,
    banner: images.city?.banner ?? profile.banner ?? images.regionalBanner,
    itineraryPhoto: images.city?.card ?? profile.itineraryPhoto ?? images.regionalCard,
    foodPhoto: images.city?.food ?? profile.foodPhoto,
  }
}

export function destinationPreviewPhoto(city: string, place: string, address?: string | null) {
  return attractionPhoto(city, place) ?? destinationProfile(city, address).banner
}

export const photoCredits = [landscapeArtwork, guilin, huangshan, jingdezhen, hangzhouGarden, dongpoPork]

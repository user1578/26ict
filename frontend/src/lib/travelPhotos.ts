export interface TravelPhoto {
  src: string
  compact?: { src: string; width: number }
  width?: number
  caption: string
  focus: string
  author: string
  source?: string
  license?: string
  licenseUrl?: string
}

function supplied(src: string, caption: string, focus: string, width?: number, compactWidth?: number): TravelPhoto {
  return {
    src: `${src}.webp`, caption, focus, author: '项目提供', width,
    compact: compactWidth ? { src: `${src}-compact.webp`, width: compactWidth } : undefined,
  }
}

export const travelPhotos = {
  shoreLight: supplied('backgrounds/home/shore-light', '暮色中的海边栈桥', '68% 50%', 1720, 850),
  mountainLake: supplied('backgrounds/home/mountain-lake', '雪峰下的山湖', '57% 59%', 1720, 850),
  desertRidge: supplied('backgrounds/home/desert-ridge', '晴空下的砂岩山', '66% 58%', 1720, 850),
  huizhou: supplied('banners/regions/anhui', '安徽 · 徽州水乡', '54% 55%', 1440, 700),
  macao: supplied('banners/cities/macao', '澳门 · 水岸与城市', '64% 58%', 1440, 700),
  beijing: supplied('banners/cities/beijing', '北京 · 紫禁城红墙', '55% 58%', 1440, 700),
  chongqing: supplied('banners/cities/chongqing', '重庆 · 两江沿岸', '58% 59%', 1440, 700),
  xiamen: supplied('banners/cities/xiamen', '厦门 · 鼓浪屿与海岸', '56% 59%', 1280, 700),
  dunhuang: supplied('banners/cities/dunhuang', '敦煌 · 鸣沙山月牙泉', '64% 56%', 1440, 700),
  guilin: supplied('banners/cities/guilin', '桂林 · 漓江晨曦', '58% 58%', 1440, 700),
  longji: supplied('banners/regions/guangxi', '广西 · 龙脊梯田', '56% 58%', 1440, 700),
  guangzhou: supplied('banners/cities/guangzhou', '广州 · 珠江两岸', '58% 58%', 1200, 700),
  zhaoxing: supplied('banners/regions/guizhou', '贵州 · 黎平肇兴侗寨', '56% 60%', 1440, 700),
  harbin: supplied('banners/cities/harbin', '哈尔滨 · 湿地与城市', '57% 60%', 1440, 700),
  hainan: supplied('banners/regions/hainan', '海南 · 海岸俯瞰', '62% 53%', 1440, 700),
  hebei: supplied('banners/regions/hebei', '河北 · 石拱桥与倒影', '54% 60%', 1440, 700),
  luoyang: supplied('banners/cities/luoyang', '洛阳 · 老君山雪景', '63% 49%', 1280, 700),
  wuhan: supplied('banners/cities/wuhan', '武汉 · 黄鹤楼与晚霞', '61% 58%', 1440, 700),
  hunan: supplied('banners/regions/hunan', '湖南 · 山间峰林', '58% 52%', 1440, 700),
  changsha: supplied('banners/cities/changsha', '长沙 · 橘子洲秋色', '54% 56%', 1440, 700),
  changbai: supplied('banners/regions/jilin', '吉林 · 长白山天池', '57% 53%', 1440, 700),
  nanjing: supplied('banners/cities/nanjing', '南京 · 城市与湖面', '57% 56%', 1440, 700),
  nanchang: supplied('banners/cities/nanchang', '南昌 · 滕王阁与赣江', '56% 62%', 1200, 700),
  dalian: supplied('banners/cities/dalian', '大连 · 星海湾桥景', '58% 55%', 1280, 700),
  grassland: supplied('banners/regions/inner-mongolia', '内蒙古 · 草原马群与蒙古包', '55% 63%', 1440, 700),
  zhongwei: supplied('banners/cities/zhongwei', '中卫 · 沙坡头沙丘', '57% 55%', 1440, 700),
  chaka: supplied('banners/regions/qinghai', '青海 · 茶卡盐湖云影', '54% 58%', 1440, 700),
  jinan: supplied('banners/cities/jinan', '济南 · 大明湖畔的超然楼', '56% 56%', 1440, 700),
  qingdao: supplied('banners/cities/qingdao', '青岛 · 红瓦与海岸', '58% 61%', 1440, 700),
  shanxi: supplied('banners/regions/shanxi', '山西 · 古塔街巷', '56% 48%', 1440, 700),
  xian: supplied('banners/cities/xian', '西安 · 钟楼灯火', '57% 56%', 1440, 700),
  shanghai: supplied('banners/cities/shanghai', '上海 · 陆家嘴天际线', '57% 59%', 1278, 700),
  chengdu: supplied('banners/cities/chengdu', '成都 · 雪山下的城市', '55% 52%', 1440, 700),
  taipei: supplied('banners/cities/taipei', '台北 · 台北 101 与天际线', '56% 59%', 1440, 700),
  tianjin: supplied('banners/cities/tianjin', '天津 · 海河与天津之眼', '54% 55%', 1440, 700),
  lhasa: supplied('banners/cities/lhasa', '拉萨 · 布达拉宫', '60% 51%', 1440, 700),
  hongkong: supplied('banners/cities/hongkong', '香港 · 维多利亚港天际线', '64% 53%', 1440, 700),
  kashgar: supplied('banners/cities/kashgar', '喀什 · 古城全景', '56% 58%', 1440, 700),
  nalati: supplied('banners/regions/xinjiang', '新疆 · 那拉提草原', '56% 59%', 1440, 700),
  lijiang: supplied('banners/cities/lijiang', '丽江 · 黑龙潭与玉龙雪山', '61% 52%', 1440, 700),
  hangzhou: supplied('banners/cities/hangzhou', '杭州 · 西湖远眺', '61% 55%', 1440, 700),
  huizhouVillage: supplied('cards/sights/huizhou-village', '安徽 · 徽州村落水岸', '50% 59%'),
  stPaul: supplied('cards/sights/macao-st-paul', '澳门 · 大三巴牌坊', '54% 52%'),
  palaceSnow: supplied('cards/sights/beijing-palace-snow', '北京 · 紫禁城雪景', '55% 58%'),
  templeOfHeaven: supplied('cards/sights/beijing-temple-of-heaven', '北京 · 天坛祈年殿', '53% 51%'),
  roastDuck: supplied('cards/food/beijing-roast-duck', '北京烤鸭 · 菜品配图', '55% 55%'),
  chongqingHotpot: supplied('cards/food/chongqing-hotpot', '重庆火锅 · 菜品配图', '53% 46%'),
  crescentLake: supplied('cards/sights/dunhuang-crescent-lake', '敦煌 · 鸣沙山与月牙泉', '52% 57%'),
  guilinPagodas: supplied('cards/sights/guilin-pagodas', '桂林 · 日月双塔夜色', '55% 50%'),
  cantonTower: supplied('cards/sights/guangzhou-canton-tower', '广州 · 广州塔', '56% 53%'),
  guangzhouDimSum: supplied('cards/food/guangzhou-dim-sum', '广式早茶 · 菜品配图', '50% 50%'),
  guiyangWraps: supplied('cards/food/guiyang-wraps', '贵阳丝娃娃 · 菜品配图', '52% 57%'),
  sanyaGuanyin: supplied('cards/sights/sanya-nanshan', '三亚 · 南山海上观音', '54% 48%'),
  hainanChicken: supplied('cards/food/hainan-chicken', '海南白切鸡 · 菜品配图', '52% 63%'),
  greatWall: supplied('cards/sights/hebei-great-wall', '河北 · 云雾里的长城', '58% 57%'),
  longmen: supplied('cards/sights/luoyang-longmen', '洛阳 · 龙门石窟造像', '49% 49%'),
  whiteHorseTemple: supplied('cards/sights/luoyang-white-horse-temple', '洛阳 · 白马寺', '54% 56%'),
  wuhanDoupi: supplied('cards/food/wuhan-doupi', '武汉豆皮 · 菜品配图', '51% 56%'),
  yellowCraneTower: supplied('cards/sights/wuhan-yellow-crane-tower', '武汉 · 黄鹤楼日景', '52% 53%'),
  changshaTofu: supplied('cards/food/changsha-tofu', '长沙臭豆腐 · 菜品配图', '47% 58%'),
  aiwanPavilion: supplied('cards/sights/changsha-aiwan-pavilion', '长沙 · 岳麓山古建', '53% 59%'),
  gardenWindow: supplied('cards/sights/jiangsu-garden-window', '江苏 · 园窗花影', '53% 53%'),
  wuyuanVillage: supplied('cards/sights/jiangxi-autumn-courtyard', '江西 · 院里晒秋', '53% 57%'),
  redWetland: supplied('cards/sights/liaoning-red-wetland', '辽宁 · 红滩步道', '51% 57%'),
  liaoningPalace: supplied('cards/sights/liaoning-palace-roofs', '辽宁 · 古建屋脊', '55% 51%'),
  grasslandTea: supplied('cards/food/inner-mongolia-milk-tea', '草原奶茶 · 饮品配图', '51% 56%'),
  ningxiaRiver: supplied('cards/sights/ningxia-river-dunes', '宁夏 · 河湾与沙丘', '55% 61%'),
  qinghaiFlowers: supplied('cards/sights/qinghai-lake-flowers', '青海 · 湖边的油菜花', '52% 58%'),
  shandongStreet: supplied('cards/sights/shandong-coastal-street', '山东 · 海边街巷', '52% 57%'),
  shanxiGrotto: supplied('cards/sights/shanxi-grotto', '山西 · 石窟造像', '49% 52%'),
  terracotta: supplied('cards/sights/xian-terracotta', '西安 · 秦兵马俑', '50% 54%'),
  shanghaiRiver: supplied('cards/sights/shanghai-bund', '上海 · 黄浦江两岸', '53% 52%'),
  shanghaiBuns: supplied('cards/food/shanghai-pan-fried-buns', '上海生煎 · 菜品配图', '52% 56%'),
  sichuanHotpot: supplied('cards/food/sichuan-hotpot', '四川火锅 · 菜品配图', '50% 57%'),
  chengduPanda: supplied('cards/sights/chengdu-panda', '四川 · 林间的大熊猫', '54% 59%'),
  taipeiTower: supplied('cards/sights/taipei-101', '台北 · 台北 101', '50% 54%'),
  taipeiRice: supplied('cards/food/taipei-braised-rice', '台式卤肉饭 · 菜品配图', '49% 62%'),
  hongkongDimSum: supplied('cards/food/hong-kong-dim-sum', '港式点心 · 菜品配图', '50% 57%'),
  xinjiangNaan: supplied('cards/food/xinjiang-naan', '新疆馕 · 菜品配图', '53% 58%'),
  lingyin: supplied('cards/sights/hangzhou-lingyin', '杭州 · 灵隐寺', '56% 52%'),
  hangzhouFish: supplied('cards/food/hangzhou-fish', '杭州鱼菜 · 菜品配图', '52% 59%'),
  hongya: supplied('cards/sights/chongqing-hongya', '重庆 · 洪崖洞吊脚楼夜景', '57% 56%'),
  wudang: supplied('cards/sights/shiyan-wudang', '湖北十堰 · 武当山古建', '53% 53%'),
} satisfies Record<string, TravelPhoto>

const photos = travelPhotos

export const provincePhotos = {
  北京: { banner: photos.beijing },
  天津: { banner: photos.tianjin },
  河北: { banner: photos.hebei, card: photos.greatWall },
  山西: { banner: photos.shanxi, card: photos.shanxiGrotto },
  内蒙古: { banner: photos.grassland },
  辽宁: { banner: photos.dalian, card: photos.redWetland },
  吉林: { banner: photos.changbai },
  黑龙江: { banner: photos.harbin },
  上海: { banner: photos.shanghai },
  江苏: { banner: photos.nanjing, card: photos.gardenWindow },
  浙江: { banner: photos.hangzhou, card: photos.lingyin },
  安徽: { banner: photos.huizhou, card: photos.huizhouVillage },
  福建: { banner: photos.xiamen },
  江西: { banner: photos.nanchang, card: photos.wuyuanVillage },
  山东: { banner: photos.qingdao, card: photos.shandongStreet },
  河南: { banner: photos.luoyang },
  湖北: { banner: photos.wuhan, card: photos.wudang },
  湖南: { banner: photos.hunan },
  广东: { banner: photos.guangzhou },
  广西: { banner: photos.longji },
  海南: { banner: photos.hainan },
  重庆: { banner: photos.chongqing },
  四川: { banner: photos.chengdu },
  贵州: { banner: photos.zhaoxing },
  云南: { banner: photos.lijiang },
  西藏: { banner: photos.lhasa },
  陕西: { banner: photos.xian },
  甘肃: { banner: photos.dunhuang },
  青海: { banner: photos.chaka, card: photos.qinghaiFlowers },
  宁夏: { banner: photos.zhongwei, card: photos.ningxiaRiver },
  新疆: { banner: photos.nalati },
  台湾: { banner: photos.taipei },
  香港: { banner: photos.hongkong },
  澳门: { banner: photos.macao },
} satisfies Record<string, { banner: TravelPhoto; card?: TravelPhoto }>

type Province = keyof typeof provincePhotos
interface CityImages { banner?: TravelPhoto; card?: TravelPhoto; food?: TravelPhoto }

export const cityPhotos: Readonly<Record<string, CityImages>> = {
  北京: { banner: photos.beijing, card: photos.palaceSnow, food: photos.roastDuck },
  天津: { banner: photos.tianjin },
  上海: { banner: photos.shanghai, card: photos.shanghaiRiver, food: photos.shanghaiBuns },
  重庆: { banner: photos.chongqing, card: photos.hongya, food: photos.chongqingHotpot },
  香港: { banner: photos.hongkong, food: photos.hongkongDimSum },
  澳门: { banner: photos.macao, card: photos.stPaul },
  台北: { banner: photos.taipei, card: photos.taipeiTower, food: photos.taipeiRice },
  广州: { banner: photos.guangzhou, card: photos.cantonTower, food: photos.guangzhouDimSum },
  哈尔滨: { banner: photos.harbin },
  沈阳: { card: photos.liaoningPalace },
  大连: { banner: photos.dalian },
  杭州: { banner: photos.hangzhou, card: photos.lingyin, food: photos.hangzhouFish },
  南京: { banner: photos.nanjing },
  南昌: { banner: photos.nanchang },
  济南: { banner: photos.jinan },
  青岛: { banner: photos.qingdao },
  厦门: { banner: photos.xiamen },
  桂林: { banner: photos.guilin, card: photos.guilinPagodas },
  龙胜各族自治县: { banner: photos.longji },
  洛阳: { banner: photos.luoyang, card: photos.longmen },
  武汉: { banner: photos.wuhan, card: photos.yellowCraneTower, food: photos.wuhanDoupi },
  十堰: { card: photos.wudang },
  长沙: { banner: photos.changsha, card: photos.aiwanPavilion, food: photos.changshaTofu },
  成都: { banner: photos.chengdu, card: photos.chengduPanda, food: photos.sichuanHotpot },
  西安: { banner: photos.xian, card: photos.terracotta },
  拉萨: { banner: photos.lhasa },
  敦煌: { banner: photos.dunhuang, card: photos.crescentLake },
  中卫: { banner: photos.zhongwei, card: photos.ningxiaRiver },
  丽江: { banner: photos.lijiang },
  黎平县: { banner: photos.zhaoxing },
  喀什: { banner: photos.kashgar, food: photos.xinjiangNaan },
  贵阳: { food: photos.guiyangWraps },
  三亚: { card: photos.sanyaGuanyin },
  海口: { food: photos.hainanChicken },
  呼和浩特: { food: photos.grasslandTea },
}

const regionCities: Partial<Record<Province, readonly string[]>> = {
  河北: ['石家庄', '承德', '秦皇岛', '保定', '唐山', '张家口', '邯郸', '赵县'],
  山西: ['太原', '大同', '晋中', '运城', '朔州', '平遥县', '应县'],
  内蒙古: ['呼和浩特', '包头', '呼伦贝尔', '鄂尔多斯', '锡林郭勒盟', '赤峰'],
  辽宁: ['沈阳', '大连', '盘锦', '丹东', '鞍山'],
  吉林: ['长春', '吉林', '延边朝鲜族自治州', '白山', '安图县', '延吉'],
  黑龙江: ['哈尔滨', '齐齐哈尔', '牡丹江', '漠河'],
  江苏: ['南京', '苏州', '无锡', '扬州', '镇江', '徐州', '南通', '常州'],
  浙江: ['杭州', '宁波', '绍兴', '嘉兴', '湖州', '舟山', '温州', '桐庐县'],
  安徽: ['黄山', '合肥', '芜湖', '安庆', '池州', '黟县', '歙县'],
  福建: ['福州', '厦门', '泉州', '漳州', '平潭县', '武夷山'],
  江西: ['南昌', '景德镇', '上饶', '九江', '赣州', '婺源县', '庐山'],
  山东: ['济南', '青岛', '烟台', '威海', '曲阜', '淄博', '泰安'],
  河南: ['郑州', '洛阳', '开封', '安阳', '南阳'],
  湖北: ['武汉', '十堰', '宜昌', '襄阳', '荆州', '恩施'],
  湖南: ['长沙', '张家界', '岳阳', '湘潭', '凤凰县'],
  广东: ['广州', '深圳', '珠海', '佛山', '潮州', '汕头', '惠州', '顺德区'],
  广西: ['南宁', '桂林', '柳州', '北海', '阳朔县', '龙胜各族自治县'],
  海南: ['海口', '三亚', '文昌', '万宁', '陵水黎族自治县'],
  四川: ['成都', '乐山', '都江堰', '绵阳', '阿坝藏族羌族自治州', '九寨沟县'],
  贵州: ['贵阳', '遵义', '凯里', '安顺', '黔东南苗族侗族自治州', '黎平县'],
  云南: ['昆明', '大理', '丽江', '香格里拉', '景洪', '西双版纳傣族自治州'],
  西藏: ['拉萨', '林芝', '日喀则', '山南', '阿里地区'],
  陕西: ['西安', '咸阳', '汉中', '延安', '渭南'],
  甘肃: ['兰州', '敦煌', '酒泉', '天水', '张掖', '嘉峪关'],
  青海: ['西宁', '海西蒙古族藏族自治州', '海东', '乌兰县'],
  宁夏: ['银川', '中卫', '石嘴山', '吴忠', '固原'],
  新疆: ['乌鲁木齐', '喀什', '伊宁', '吐鲁番', '阿勒泰', '伊犁哈萨克自治州', '新源县'],
  台湾: ['台北', '新北', '台中', '台南', '高雄', '花莲县'],
}

const cityRegions = new Map(Object.entries(regionCities).flatMap(([province, cities]) =>
  cities.map(city => [city, province as Province] as const)))
const provinceNames = Object.keys(provincePhotos) as Province[]

function regionalPhoto(photo: TravelPhoto | undefined, provinceOnly: boolean) {
  if (!photo || provinceOnly) return photo
  return { ...photo, caption: `同省风景 · ${photo.caption}` }
}

export function destinationImages(city: string, address?: string | null) {
  const cityImage = Object.hasOwn(cityPhotos, city) ? cityPhotos[city] : undefined
  const province = cityRegions.get(city)
    ?? provinceNames.find(name => address?.trim().replaceAll('臺', '台').startsWith(name))
    ?? provinceNames.find(name => city === name || city.startsWith(`${name}省`) || city.startsWith(name) && city.endsWith('自治区'))
  const regional: { banner: TravelPhoto; card?: TravelPhoto } | undefined = province && provincePhotos[province]
  const provinceOnly = !!province && (city === province || city.endsWith('省') || city.endsWith('自治区'))
  return {
    city: cityImage,
    regionalBanner: regionalPhoto(regional?.banner, provinceOnly),
    regionalCard: regionalPhoto(regional?.card, provinceOnly),
  }
}

interface SightPhoto { city: string; names: readonly string[]; photo: TravelPhoto }

const sightPhotos: SightPhoto[] = [
  { city: '北京', names: ['故宫', '故宫博物院', '紫禁城'], photo: photos.palaceSnow },
  { city: '北京', names: ['天坛', '天坛公园', '祈年殿', '天坛祈年殿'], photo: photos.templeOfHeaven },
  { city: '澳门', names: ['大三巴', '大三巴牌坊'], photo: photos.stPaul },
  { city: '重庆', names: ['洪崖洞', '洪崖洞民俗风貌区', '洪崖洞风景区'], photo: photos.hongya },
  { city: '厦门', names: ['鼓浪屿', '鼓浪屿风景区'], photo: photos.xiamen },
  { city: '敦煌', names: ['鸣沙山', '月牙泉', '鸣沙山月牙泉', '鸣沙山月牙泉景区'], photo: photos.crescentLake },
  { city: '桂林', names: ['日月双塔', '日月双塔文化公园'], photo: photos.guilinPagodas },
  { city: '龙胜各族自治县', names: ['龙脊梯田', '龙脊梯田风景区'], photo: photos.longji },
  { city: '广州', names: ['广州塔'], photo: photos.cantonTower },
  { city: '三亚', names: ['南山海上观音', '海上观音'], photo: photos.sanyaGuanyin },
  { city: '洛阳', names: ['龙门石窟', '龙门石窟景区'], photo: photos.longmen },
  { city: '洛阳', names: ['白马寺'], photo: photos.whiteHorseTemple },
  { city: '洛阳', names: ['老君山', '老君山风景名胜区', '老君山景区'], photo: photos.luoyang },
  { city: '武汉', names: ['黄鹤楼', '黄鹤楼公园'], photo: photos.yellowCraneTower },
  { city: '十堰', names: ['武当山', '武当山风景区'], photo: photos.wudang },
  { city: '长沙', names: ['橘子洲', '橘子洲头', '橘子洲景区'], photo: photos.changsha },
  { city: '长沙', names: ['岳麓山', '岳麓山风景名胜区'], photo: photos.aiwanPavilion },
  { city: '南昌', names: ['滕王阁', '滕王阁景区'], photo: photos.nanchang },
  { city: '大连', names: ['星海湾大桥', '星海湾跨海大桥'], photo: photos.dalian },
  { city: '济南', names: ['超然楼', '大明湖', '大明湖风景区'], photo: photos.jinan },
  { city: '西安', names: ['秦始皇帝陵博物院', '兵马俑', '秦始皇兵马俑博物馆'], photo: photos.terracotta },
  { city: '西安', names: ['西安钟楼', '钟楼'], photo: photos.xian },
  { city: '杭州', names: ['灵隐寺', '灵隐'], photo: photos.lingyin },
  { city: '杭州', names: ['西湖', '西湖风景区', '西湖风景名胜区'], photo: photos.hangzhou },
  { city: '上海', names: ['外滩', '上海外滩'], photo: photos.shanghaiRiver },
  { city: '天津', names: ['天津之眼', '天津之眼摩天轮'], photo: photos.tianjin },
  { city: '台北', names: ['台北101', '台北101大楼'], photo: photos.taipeiTower },
  { city: '拉萨', names: ['布达拉宫'], photo: photos.lhasa },
  { city: '黎平县', names: ['肇兴侗寨'], photo: photos.zhaoxing },
  { city: '中卫', names: ['沙坡头', '沙坡头旅游景区'], photo: photos.zhongwei },
  { city: '丽江', names: ['黑龙潭', '黑龙潭公园', '丽江黑龙潭'], photo: photos.lijiang },
]

export function attractionPhoto(city: string, place: string) {
  const key = city.trim().replace(/市$|特别行政区$/u, '').replaceAll('臺', '台')
  const name = place.trim().replaceAll(/\s+/gu, '').replaceAll('臺', '台')
  return sightPhotos.find(sight => sight.city === key && sight.names.includes(name))?.photo
}

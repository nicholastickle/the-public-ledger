import HeroSection from './components/hero/HeroSection';
import DepartureBoardSection from './components/board/DepartureBoardSection';
import RegulationBoardSection from './components/board/RegulationBoardSection';
import Footer from './components/navigation/Footer';
import { fetchAllBills, fetchAllRegulations } from './lib/api';

export default async function Home() {
  const [bills, regulations] = await Promise.all([
    fetchAllBills({ status: 'active' }),
    fetchAllRegulations(),
  ]);

  return (
    <>
      <main>
        <HeroSection />
        <DepartureBoardSection bills={bills} />
        <RegulationBoardSection regulations={regulations} />
      </main>
      <Footer />
    </>
  );
}

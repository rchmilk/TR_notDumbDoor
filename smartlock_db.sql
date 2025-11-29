-- phpMyAdmin SQL Dump
-- version 5.2.1
-- https://www.phpmyadmin.net/
--
-- Host: 127.0.0.1
-- Generation Time: Nov 29, 2025 at 04:42 AM
-- Server version: 10.4.32-MariaDB
-- PHP Version: 8.2.12

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";


/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

--
-- Database: `smartlock_db`
--

-- --------------------------------------------------------

--
-- Table structure for table `config`
--

CREATE TABLE `config` (
  `id` int(11) NOT NULL,
  `auto_lock_delay` int(11) NOT NULL DEFAULT 30,
  `updated_at` datetime NOT NULL,
  `schedule_enabled` tinyint(1) NOT NULL DEFAULT 0,
  `schedule_lock_time` varchar(5) NOT NULL DEFAULT '22:00',
  `schedule_unlock_time` varchar(5) NOT NULL DEFAULT '06:00',
  `active_days` varchar(255) DEFAULT 'mon,tue,wed,thu,fri'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `config`
--

INSERT INTO `config` (`id`, `auto_lock_delay`, `updated_at`, `schedule_enabled`, `schedule_lock_time`, `schedule_unlock_time`, `active_days`) VALUES
(1, 0, '2025-11-29 09:33:55', 0, '22:00', '06:00', '');

-- --------------------------------------------------------

--
-- Table structure for table `door_status`
--

CREATE TABLE `door_status` (
  `id` int(11) NOT NULL,
  `locked` tinyint(1) NOT NULL,
  `last_access` datetime NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `door_status`
--

INSERT INTO `door_status` (`id`, `locked`, `last_access`) VALUES
(1, 1, '2025-11-29 09:52:22');

-- --------------------------------------------------------

--
-- Table structure for table `logs`
--

CREATE TABLE `logs` (
  `id` int(11) NOT NULL,
  `action` varchar(20) NOT NULL,
  `timestamp` datetime NOT NULL,
  `success` tinyint(1) NOT NULL,
  `snapshot_data` longblob DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `logs`
--

INSERT INTO `logs` (`id`, `action`, `timestamp`, `success`, `snapshot_data`) VALUES
(45, 'unlock (manual)', '2025-11-15 22:59:21', 1, NULL),
(46, 'lock (manual)', '2025-11-15 22:59:21', 1, NULL),
(47, 'lock (manual)', '2025-11-15 23:01:59', 1, NULL),
(48, 'unlock (fail)', '2025-11-19 10:24:43', 0, NULL),
(49, 'unlock (fail)', '2025-11-19 10:24:45', 0, NULL),
(50, 'unlock (fail)', '2025-11-19 10:24:46', 0, NULL),
(51, 'unlock (fail)', '2025-11-19 10:27:33', 0, NULL),
(52, 'unlock (fail)', '2025-11-19 10:27:51', 0, NULL),
(53, 'unlock (fail)', '2025-11-19 10:27:54', 0, NULL),
(54, 'unlock (manual)', '2025-11-19 10:48:38', 1, NULL),
(55, 'lock (manual)', '2025-11-19 10:48:52', 1, NULL),
(56, 'unlock (manual)', '2025-11-19 11:00:42', 1, NULL),
(57, 'unlock (fail)', '2025-11-19 11:00:44', 0, NULL),
(58, 'lock (auto)', '2025-11-19 11:04:11', 1, NULL),
(59, 'unlock (fail)', '2025-11-19 12:00:24', 0, NULL),
(60, 'unlock (manual)', '2025-11-19 12:00:28', 1, NULL),
(61, 'lock (manual)', '2025-11-19 12:30:20', 1, NULL),
(62, 'lock (manual)', '2025-11-19 12:43:23', 1, NULL),
(63, 'lock (manual)', '2025-11-19 13:01:10', 1, NULL),
(66, 'lock (manual)', '2025-11-29 09:51:41', 1, NULL);

-- --------------------------------------------------------

--
-- Table structure for table `otp_codes`
--

CREATE TABLE `otp_codes` (
  `id` int(11) NOT NULL,
  `code` varchar(10) NOT NULL,
  `created_at` datetime NOT NULL,
  `is_used` tinyint(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

--
-- Dumping data for table `otp_codes`
--

INSERT INTO `otp_codes` (`id`, `code`, `created_at`, `is_used`) VALUES
(1, '490811', '2025-11-29 09:33:27', 1);

--
-- Indexes for dumped tables
--

--
-- Indexes for table `config`
--
ALTER TABLE `config`
  ADD PRIMARY KEY (`id`);

--
-- Indexes for table `door_status`
--
ALTER TABLE `door_status`
  ADD PRIMARY KEY (`id`);

--
-- Indexes for table `logs`
--
ALTER TABLE `logs`
  ADD PRIMARY KEY (`id`);

--
-- Indexes for table `otp_codes`
--
ALTER TABLE `otp_codes`
  ADD PRIMARY KEY (`id`);

--
-- AUTO_INCREMENT for dumped tables
--

--
-- AUTO_INCREMENT for table `logs`
--
ALTER TABLE `logs`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=68;

--
-- AUTO_INCREMENT for table `otp_codes`
--
ALTER TABLE `otp_codes`
  MODIFY `id` int(11) NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=2;
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
